from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageDraw, ImageFilter, ImageOps


@dataclass(frozen=True)
class Variation:
    name: str
    crop: bool
    pre_detail: bool
    pre_unsharp: bool
    pre_thicken: int
    threshold: int
    post_thicken: int
    margin: int = 2
    # New Advanced Modifiers
    edge_enhance: bool = False
    equalize: bool = False
    dither: bool = False


class DiagramOptimizer:
    """
    Generates 12 monochrome BMP variants of a source diagram so the user
    can choose the most legible result for the HP50g GROB workflow.
    """

    RESIZE_METHOD = Image.Resampling.LANCZOS

    def __init__(
        self,
        white_crop_threshold: int = 245,
        preview_scale: int = 3,
    ) -> None:
        self.white_crop_threshold = white_crop_threshold
        self.preview_scale = preview_scale

    def _crop_white_borders(self, gray: Image.Image) -> Image.Image:
        lut = [0 if value >= self.white_crop_threshold else 255 for value in range(256)]
        mask = gray.point(lut, mode="L")
        bbox = mask.getbbox()
        if bbox is None:
            return gray.copy()
        return gray.crop(bbox)

    def _resize_to_fit(self, img: Image.Image, target_w: int, target_h: int, margin: int) -> Image.Image:
        src_w, src_h = img.size
        usable_w = max(1, target_w - 2 * margin)
        usable_h = max(1, target_h - 2 * margin)

        scale = min(usable_w / src_w, usable_h / src_h)
        new_w = max(1, int(round(src_w * scale)))
        new_h = max(1, int(round(src_h * scale)))
        return img.resize((new_w, new_h), resample=self.RESIZE_METHOD)

    def _binarize(self, img: Image.Image, threshold: int) -> Image.Image:
        lut = [0 if value <= threshold else 255 for value in range(256)]
        return img.point(lut, mode="L")

    def _thicken_lines(self, img: Image.Image, amount: int) -> Image.Image:
        if amount <= 0:
            return img
        for _ in range(amount):
            # MinFilter expands dark regions in a black-on-white image
            img = img.filter(ImageFilter.MinFilter(size=3))
        return img

    def _center_on_canvas(self, img: Image.Image, target_w: int, target_h: int) -> Image.Image:
        canvas = Image.new("L", (target_w, target_h), 255)
        offset_x = (target_w - img.width) // 2
        offset_y = (target_h - img.height) // 2
        canvas.paste(img, (offset_x, offset_y))
        return canvas

    def _prepare_base(self, input_path: Path) -> Image.Image:
        if not input_path.exists():
            raise FileNotFoundError(f"Input file not found: {input_path}")
        return Image.open(input_path).convert("L")

    def _apply_variation(
        self,
        base_gray: Image.Image,
        variation: Variation,
        target_w: int,
        target_h: int,
        thicken_amount: int,
    ) -> Image.Image:
        img = base_gray.copy()
        
        # 1. Global Contrast Correction
        if variation.equalize:
            img = ImageOps.equalize(img)
        else:
            img = ImageOps.autocontrast(img, cutoff=0)

        # 2. Border Cropping
        if variation.crop:
            img = self._crop_white_borders(img)

        # 3. High-Res Filtering
        if variation.edge_enhance:
            img = img.filter(ImageFilter.EDGE_ENHANCE_MORE)
        if variation.pre_detail:
            img = img.filter(ImageFilter.DETAIL)
        if variation.pre_unsharp:
            img = img.filter(ImageFilter.UnsharpMask(radius=1, percent=180, threshold=2))

        # 4. Pre-Resize Dilation
        actual_pre_thicken = max(0, variation.pre_thicken + thicken_amount - 2)
        img = self._thicken_lines(img, actual_pre_thicken)
        
        # 5. Downscale
        img = self._resize_to_fit(img, target_w, target_h, variation.margin)

        # 6. Binarization Strategy
        if variation.dither:
            # Let Pillow use Floyd-Steinberg halftoning for shaded images/photos
            img = img.convert("1", dither=Image.Dither.FLOYDSTEINBERG).convert("L")
        else:
            # Hard threshold for crisp diagrams
            img = self._binarize(img, variation.threshold)

        # 7. Post-Resize Dilation
        img = self._thicken_lines(img, variation.post_thicken)
        
        # 8. Canvas Formatting
        img = self._center_on_canvas(img, target_w, target_h)
        return img.convert("1", dither=Image.Dither.NONE)

    def _default_variations(self) -> list[Variation]:
        return [
            # --- Standard Diagram Optimizations ---
            Variation("01_standard_soft", True, True, False, 2, 150, 0),
            Variation("02_standard_strong", True, True, False, 3, 125, 0),
            Variation("03_post_thicken_only", True, False, True, 0, 165, 1),
            Variation("04_hybrid_thicken", True, True, True, 1, 145, 1),
            
            # --- Advanced Filtering ---
            Variation("05_fine_lines", True, False, True, 1, 175, 0),
            Variation(
                name="06_edge_enhanced", # Great for blurry inputs or faint pencil lines
                crop=True, pre_detail=False, pre_unsharp=False, pre_thicken=1, 
                threshold=150, post_thicken=0, edge_enhance=True
            ),
            Variation(
                name="07_equalized_contrast", # Great for diagrams with gray backgrounds/bad lighting
                crop=True, pre_detail=True, pre_unsharp=False, pre_thicken=2, 
                threshold=140, post_thicken=0, equalize=True
            ),
            Variation(
                name="08_dithered_photo", # Mandatory if the image is a photo or has 3D gradients
                crop=True, pre_detail=False, pre_unsharp=True, pre_thicken=0, 
                threshold=128, post_thicken=0, dither=True
            ),

            # --- Structural Overrides ---
            Variation("09_fullframe_margin", False, True, False, 2, 135, 0, margin=1),
            Variation("10_extreme_bold", True, True, True, 4, 110, 1),
            Variation("11_extreme_thin", True, False, False, 0, 200, 0),
            Variation("12_raw_baseline", False, False, False, 0, 128, 0), # No processing
        ]

    def _build_preview(self, images: list[tuple[str, Image.Image]], output_path: Path) -> None:
        if not images:
            return

        cell_w = images[0][1].width * self.preview_scale
        cell_h = images[0][1].height * self.preview_scale
        label_h = 22
        gap = 10
        cols = 3 # Expanded to 3 columns to fit 12 variations nicely
        rows = (len(images) + cols - 1) // cols

        preview_w = cols * cell_w + (cols + 1) * gap
        preview_h = rows * (cell_h + label_h) + (rows + 1) * gap
        preview = Image.new("L", (preview_w, preview_h), 255)
        draw = ImageDraw.Draw(preview)

        for idx, (name, img) in enumerate(images):
            row = idx // cols
            col = idx % cols
            x = gap + col * (cell_w + gap)
            y = gap + row * (cell_h + label_h + gap)

            # Nearest neighbor keeps the pixels razor sharp in the preview
            scaled = img.convert("L").resize((cell_w, cell_h), resample=Image.Resampling.NEAREST)
            preview.paste(scaled, (x, y))
            draw.rectangle((x - 1, y - 1, x + cell_w, y + cell_h), outline=0)
            draw.text((x + 2, y + cell_h + 4), name, fill=0)

        preview.save(output_path, format="PNG")

    def process_diagram(
        self,
        input_path_str: str,
        output_dir_str: str,
        target_w: int = 130,
        target_h: int = 72,
        thicken_amount: int = 2,
    ) -> list[Path]:
        input_path = Path(input_path_str)
        output_dir = Path(output_dir_str)
        output_dir.mkdir(parents=True, exist_ok=True)

        print(f"[INFO] Optimizing image: {input_path.name}")
        print(f"[INFO] Writing 12 variations to: {output_dir}")

        base_gray = self._prepare_base(input_path)
        base_name = input_path.stem
        saved_paths: list[Path] = []
        preview_items: list[tuple[str, Image.Image]] = []

        for variation in self._default_variations():
            final_image = self._apply_variation(
                base_gray,
                variation,
                target_w,
                target_h,
                thicken_amount,
            )
            output_path = output_dir / f"{base_name}_{variation.name}.bmp"
            final_image.save(output_path, format="BMP")
            saved_paths.append(output_path)
            preview_items.append((variation.name, final_image))

        preview_path = output_dir / f"{base_name}_preview.png"
        self._build_preview(preview_items, preview_path)
        print(f"[OK] Preview generated: {preview_path.name}")

        return saved_paths

# --- Example Usage ---
if __name__ == "__main__":
    optimizer = DiagramOptimizer()

    optimizer.process_diagram(
        "test/input/diagram_highres.png",
        "test/output/0_optimized_diagram_variations",
        target_w=130,
        target_h=72,
        thicken_amount=3, # Base amount (variations will scale around this)
    )