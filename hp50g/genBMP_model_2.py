"""
diagram_optimizer.py  (v3 – multi-variation)
=============================================
Generates a configurable grid of 1-bit BMP variants from any source diagram so
the user can pick the most legible result for the HP50g / TGV2 low-res display.

New in v3
---------
  Variation fields   : gamma, denoise, edge_enhance, dither, invert,
                       unsharp_radius/percent/threshold (all configurable)
  New helper methods : _flatten_alpha, _auto_invert_if_dark, _apply_gamma,
                       _denoise, _edge_enhance, _dither_floyd, _dither_bayer
  14 built-in presets covering: fine-line art, photos, dark-bg, heavy noise,
                       edge-heavy diagrams, and high-dpi circuit schematics
  Preview PNG        : 3-column grid with name labels (configurable scale)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps


# ──────────────────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Variation:
    # ── Required (no defaults) ────────────────────────────────────────────────
    name:        str
    crop:        bool
    pre_detail:  bool
    pre_unsharp: bool
    pre_thicken: int
    threshold:   int
    post_thicken: int

    # ── Optional (with defaults) ──────────────────────────────────────────────
    margin:            int   = 2      # canvas padding in px
    gamma:             float = 1.0    # <1 brightens midtones, >1 darkens them
    denoise:           bool  = False  # median-filter pass before thickening
    edge_enhance:      bool  = False  # EDGE_ENHANCE_MORE before thickening
    dither:            str   = "none" # "none" | "floyd" | "bayer"
    invert:            bool  = False  # force-invert (e.g. white-on-dark source)
    unsharp_radius:    float = 1.0
    unsharp_percent:   int   = 180
    unsharp_threshold: int   = 2


# ──────────────────────────────────────────────────────────────────────────────
class DiagramOptimizer:
    """
    Converts a high-resolution source image into multiple 1-bit BMP variants and
    writes a side-by-side preview PNG for quick visual comparison.

    Parameters
    ----------
    white_crop_threshold : pixels brighter than this are considered white border.
    preview_scale        : integer upscale applied to each cell in the preview PNG.
    preview_cols         : number of columns in the preview grid.
    auto_invert          : globally auto-flip dark-background images before any
                           per-variation processing.
    """

    RESIZE_METHOD = Image.Resampling.LANCZOS

    def __init__(
        self,
        white_crop_threshold: int  = 245,
        preview_scale:        int  = 3,
        preview_cols:         int  = 3,
        auto_invert:          bool = True,
    ) -> None:
        self.white_crop_threshold = white_crop_threshold
        self.preview_scale        = preview_scale
        self.preview_cols         = preview_cols
        self.auto_invert          = auto_invert

    # ── Static / private helpers ──────────────────────────────────────────────

    @staticmethod
    def _flatten_alpha(img: Image.Image) -> Image.Image:
        """Composite RGBA / LA transparency onto a white background."""
        if img.mode in ("RGBA", "LA", "PA"):
            bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
            bg.paste(img.convert("RGBA"), mask=img.split()[-1])
            return bg.convert("RGB")
        return img

    @staticmethod
    def _needs_invert(gray: Image.Image, bright_limit: float = 0.50) -> bool:
        """Return True when the image mean brightness implies a dark background."""
        arr = np.array(gray, dtype=np.float32) / 255.0
        return float(arr.mean()) < bright_limit

    @staticmethod
    def _apply_gamma(gray: Image.Image, gamma: float) -> Image.Image:
        """Apply a gamma correction LUT.  gamma<1 → brighter midtones."""
        if abs(gamma - 1.0) < 1e-3:
            return gray
        lut = [round(255 * (i / 255) ** gamma) for i in range(256)]
        return gray.point(lut)

    @staticmethod
    def _denoise(gray: Image.Image) -> Image.Image:
        """Suppress speckle noise with a 3×3 median filter."""
        return gray.filter(ImageFilter.MedianFilter(size=3))

    @staticmethod
    def _edge_enhance(gray: Image.Image) -> Image.Image:
        """Boost edge contrast (useful for lightly-drawn diagrams)."""
        return gray.filter(ImageFilter.EDGE_ENHANCE_MORE)

    @staticmethod
    def _dither_floyd(gray: Image.Image, threshold: int = 128) -> Image.Image:
        """Floyd-Steinberg error-diffusion dithering → 0/255 L-mode image."""
        mono = gray.convert("1")           # Pillow default = Floyd-Steinberg
        return mono.convert("L")

    @staticmethod
    def _dither_bayer(gray: Image.Image) -> Image.Image:
        """Ordered 4×4 Bayer matrix dithering → 0/255 L-mode image."""
        arr = np.array(gray, dtype=np.float32) / 255.0
        bayer = np.array(
            [[ 0,  8,  2, 10],
             [12,  4, 14,  6],
             [ 3, 11,  1,  9],
             [15,  7, 13,  5]], dtype=np.float32
        ) / 16.0
        h, w = arr.shape
        tiled = np.tile(bayer, (h // 4 + 1, w // 4 + 1))[:h, :w]
        result = ((arr > tiled) * 255).astype(np.uint8)
        return Image.fromarray(result)

    def _crop_white_borders(self, gray: Image.Image) -> Image.Image:
        lut  = [0 if v >= self.white_crop_threshold else 255 for v in range(256)]
        mask = gray.point(lut, mode="L")
        bbox = mask.getbbox()
        return gray.crop(bbox) if bbox else gray.copy()

    def _resize_to_fit(
        self, img: Image.Image, target_w: int, target_h: int, margin: int
    ) -> Image.Image:
        usable_w = max(1, target_w - 2 * margin)
        usable_h = max(1, target_h - 2 * margin)
        scale    = min(usable_w / img.width, usable_h / img.height)
        new_w    = max(1, round(img.width  * scale))
        new_h    = max(1, round(img.height * scale))
        return img.resize((new_w, new_h), resample=self.RESIZE_METHOD)

    def _binarize(self, img: Image.Image, threshold: int) -> Image.Image:
        """Hard LUT threshold → 0/255 L-mode."""
        lut = [0 if v <= threshold else 255 for v in range(256)]
        return img.point(lut, mode="L")

    def _thicken_lines(self, img: Image.Image, amount: int) -> Image.Image:
        """Morphological dilation via repeated 3×3 MinFilter passes."""
        for _ in range(max(0, amount)):
            img = img.filter(ImageFilter.MinFilter(size=3))
        return img

    def _center_on_canvas(
        self, img: Image.Image, target_w: int, target_h: int
    ) -> Image.Image:
        canvas   = Image.new("L", (target_w, target_h), 255)
        offset_x = (target_w - img.width)  // 2
        offset_y = (target_h - img.height) // 2
        canvas.paste(img, (offset_x, offset_y))
        return canvas

    def _prepare_base(self, input_path: Path) -> Image.Image:
        if not input_path.exists():
            raise FileNotFoundError(f"Input file not found: {input_path}")
        raw  = Image.open(input_path)
        gray = self._flatten_alpha(raw).convert("L")
        if self.auto_invert and self._needs_invert(gray):
            gray = ImageOps.invert(gray)
            print("[INFO] Dark background detected — inverted automatically.")
        return gray

    # ── Core variation processor ──────────────────────────────────────────────

    def _apply_variation(
        self,
        base_gray:      Image.Image,
        variation:      Variation,
        target_w:       int,
        target_h:       int,
        thicken_amount: int,
    ) -> Image.Image:
        img = base_gray.copy()

        # ── Global stretch ────────────────────────────────────────────────────
        img = ImageOps.autocontrast(img, cutoff=0)

        # ── Optional per-variation invert (e.g. schematic on dark bg) ─────────
        if variation.invert:
            img = ImageOps.invert(img)

        # ── Gamma correction ──────────────────────────────────────────────────
        if abs(variation.gamma - 1.0) > 1e-3:
            img = self._apply_gamma(img, variation.gamma)

        # ── Crop white borders ────────────────────────────────────────────────
        if variation.crop:
            img = self._crop_white_borders(img)

        # ── Denoising ─────────────────────────────────────────────────────────
        if variation.denoise:
            img = self._denoise(img)

        # ── Pre-resize sharpening / edge work ─────────────────────────────────
        if variation.pre_detail:
            img = img.filter(ImageFilter.DETAIL)

        if variation.edge_enhance:
            img = self._edge_enhance(img)

        if variation.pre_unsharp:
            img = img.filter(ImageFilter.UnsharpMask(
                radius    = variation.unsharp_radius,
                percent   = variation.unsharp_percent,
                threshold = variation.unsharp_threshold,
            ))

        # ── Pre-resize line thickening (source space = survives downscale) ────
        effective_pre = max(0, variation.pre_thicken + thicken_amount - 2)
        img = self._thicken_lines(img, effective_pre)

        # ── Resize to fit target canvas ───────────────────────────────────────
        img = self._resize_to_fit(img, target_w, target_h, variation.margin)

        # ── Binarize / dither ─────────────────────────────────────────────────
        if variation.dither == "floyd":
            img = self._dither_floyd(img)
        elif variation.dither == "bayer":
            img = self._dither_bayer(img)
        else:
            img = self._binarize(img, variation.threshold)

        # ── Post-resize thickening (output space) ─────────────────────────────
        if variation.post_thicken > 0:
            img = self._thicken_lines(img, variation.post_thicken)

        # ── Centre on final canvas ────────────────────────────────────────────
        img = self._center_on_canvas(img, target_w, target_h)
        return img.convert("1")

    # ── Built-in variation presets ────────────────────────────────────────────

    def _default_variations(self) -> list[Variation]:
        return [
            # 01 — Soft pre-thicken, cropped (original fine-line baseline)
            Variation(
                name="01_crop_prethicken_soft",
                crop=True, pre_detail=True, pre_unsharp=False,
                pre_thicken=2, threshold=150, post_thicken=0,
            ),
            # 02 — Heavy pre-thicken, tight threshold (strong line survival)
            Variation(
                name="02_crop_prethicken_strong",
                crop=True, pre_detail=True, pre_unsharp=False,
                pre_thicken=3, threshold=125, post_thicken=0,
            ),
            # 03 — Unsharp + post-thicken (good for blurry/scanned sources)
            Variation(
                name="03_crop_postthicken",
                crop=True, pre_detail=False, pre_unsharp=True,
                pre_thicken=0, threshold=165, post_thicken=1,
            ),
            # 04 — Hybrid: both pre and post thicken + unsharp
            Variation(
                name="04_crop_hybrid",
                crop=True, pre_detail=True, pre_unsharp=True,
                pre_thicken=1, threshold=145, post_thicken=1,
            ),
            # 05 — Full-frame (no crop), minimal margin (fits more content)
            Variation(
                name="05_fullframe_prethicken",
                crop=False, pre_detail=True, pre_unsharp=False,
                pre_thicken=2, threshold=135, post_thicken=0, margin=1,
            ),
            # 06 — Fine lines: strong unsharp, lighter threshold
            Variation(
                name="06_crop_fine_lines",
                crop=True, pre_detail=False, pre_unsharp=True,
                pre_thicken=1, threshold=175, post_thicken=0,
            ),
            # 07 — Floyd-Steinberg dithering (best for photos / grey gradients)
            Variation(
                name="07_floyd_dither",
                crop=True, pre_detail=True, pre_unsharp=False,
                pre_thicken=1, threshold=128, post_thicken=0,
                dither="floyd",
            ),
            # 08 — Bayer ordered dithering (structured dot pattern)
            Variation(
                name="08_bayer_dither",
                crop=True, pre_detail=True, pre_unsharp=False,
                pre_thicken=1, threshold=128, post_thicken=0,
                dither="bayer",
            ),
            # 09 — Gamma darkening: pull mid-grey lines toward black
            Variation(
                name="09_gamma_darken",
                crop=True, pre_detail=True, pre_unsharp=False,
                pre_thicken=2, threshold=140, post_thicken=0,
                gamma=1.6,
            ),
            # 10 — Gamma brightening: recover detail in very dark diagrams
            Variation(
                name="10_gamma_brighten",
                crop=True, pre_detail=True, pre_unsharp=False,
                pre_thicken=2, threshold=155, post_thicken=0,
                gamma=0.6,
            ),
            # 11 — Edge-enhanced: emphasise stroke outlines before thickening
            Variation(
                name="11_edge_enhanced",
                crop=True, pre_detail=False, pre_unsharp=False,
                pre_thicken=2, threshold=130, post_thicken=0,
                edge_enhance=True,
            ),
            # 12 — Denoise + gentle unsharp: for photos / noisy raster exports
            Variation(
                name="12_denoise_unsharp",
                crop=True, pre_detail=False, pre_unsharp=True,
                pre_thicken=1, threshold=150, post_thicken=0,
                denoise=True, unsharp_radius=2.0, unsharp_percent=140,
            ),
            # 13 — Maximum thickening: for ultra-fine circuit schematics
            Variation(
                name="13_max_thicken",
                crop=True, pre_detail=True, pre_unsharp=True,
                pre_thicken=4, threshold=120, post_thicken=1, margin=1,
            ),
            # 14 — Minimal pipeline: for already-clean binary-ish artwork
            Variation(
                name="14_minimal",
                crop=True, pre_detail=False, pre_unsharp=False,
                pre_thicken=0, threshold=160, post_thicken=0, margin=3,
            ),
        ]

    # ── Preview builder ───────────────────────────────────────────────────────

    def _build_preview(
        self,
        images:      list[tuple[str, Image.Image]],
        output_path: Path,
    ) -> None:
        if not images:
            return

        scale   = self.preview_scale
        cols    = self.preview_cols
        cell_w  = images[0][1].width  * scale
        cell_h  = images[0][1].height * scale
        label_h = 18
        gap     = 6
        rows    = (len(images) + cols - 1) // cols

        canvas_w = cols * cell_w + (cols + 1) * gap
        canvas_h = rows * (cell_h + label_h) + (rows + 1) * gap
        preview  = Image.new("L", (canvas_w, canvas_h), 240)
        draw     = ImageDraw.Draw(preview)

        for idx, (name, img) in enumerate(images):
            row = idx // cols
            col = idx % cols
            x   = gap + col * (cell_w + gap)
            y   = gap + row * (cell_h + label_h + gap)

            scaled = img.convert("L").resize(
                (cell_w, cell_h), resample=Image.Resampling.NEAREST
            )
            preview.paste(scaled, (x, y))
            draw.rectangle((x - 1, y - 1, x + cell_w, y + cell_h), outline=0)
            draw.text((x + 2, y + cell_h + 2), name[:28], fill=0)

        preview.save(output_path, format="PNG")

    # ── Public API ────────────────────────────────────────────────────────────

    def process_diagram(
        self,
        input_path_str: str,
        output_dir_str: str,
        target_w:       int = 130,
        target_h:       int = 72,
        thicken_amount: int = 2,
        variations:     list[Variation] | None = None,
    ) -> list[Path]:
        """
        Process one source image into multiple 1-bit BMP variants.

        Parameters
        ----------
        input_path_str : source image (any format Pillow supports).
        output_dir_str : output directory (created if absent).
        target_w/h     : pixel dimensions of each output BMP.
        thicken_amount : global dilation bias added to each variation's
                         pre_thicken (effective = variation.pre_thicken
                         + thicken_amount - 2).
        variations     : custom list of Variation objects; uses the 14 built-in
                         presets when None.

        Returns
        -------
        List of Paths pointing to the saved BMP files.
        """
        input_path = Path(input_path_str)
        output_dir = Path(output_dir_str)
        output_dir.mkdir(parents=True, exist_ok=True)

        print(f"[INFO] Source : '{input_path.name}'")
        print(f"[INFO] Output : {output_dir}")

        base_gray     = self._prepare_base(input_path)
        base_name     = input_path.stem
        saved_paths:  list[Path]                    = []
        preview_items: list[tuple[str, Image.Image]] = []

        for v in (variations or self._default_variations()):
            result = self._apply_variation(
                base_gray, v, target_w, target_h, thicken_amount
            )
            out = output_dir / f"{base_name}_{v.name}.bmp"
            result.save(out, format="BMP")
            saved_paths.append(out)
            preview_items.append((v.name, result))
            print(f"  [OK] {out.name}")

        preview_path = output_dir / f"{base_name}_preview.png"
        self._build_preview(preview_items, preview_path)
        print(f"  [OK] {preview_path.name}")
        print(f"[DONE] {len(saved_paths)} variants written.")

        return saved_paths


# ── Example Usage ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    optimizer = DiagramOptimizer()

    # Example: thicken input lines heavily for maximum low-res survivability
    optimizer.process_diagram(
        "test/input/diagram_2.png",
        "test/output/2_optimized_diagram_variations",
        target_w=130,
        target_h=72,
        thicken_amount=3,
    )
