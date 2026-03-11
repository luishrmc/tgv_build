# HP50g TGV Project Builder

This toolchain is a Python-based orchestrator designed to transform complex LaTeX documents—including advanced mathematical notation and diagrams—into optimized **.T49** binary files for the HP50g graphing calculator. These files are specifically formatted for viewing with the **TGV (Text/Graphic Viewer)** library.

---

## ⚠️ Requirements & Limitations

* **TGV Library Required:** You **must** have **TGV2 version 1.1** installed on your HP50g to view the generated files. You can download it here: [https://www.hpcalc.org/details/6414](https://www.hpcalc.org/details/6414).
* **No Automatic Transfer:** This system only handles the **creation** of the `.T49` file. You must manually transfer the resulting file to your calculator (via SD card or connectivity software).
* **Python Dependencies:** Requires `Pillow` (PIL) for image processing and `numpy` for advanced diagram optimization.

---

## 🚀 How to Use

The system is managed through `main.py`, which orchestrates the four main stages of production.

### 1. Project Structure

Organize your project directory as follows:

```text
Project_Folder/
├── hp.tex           # Main source file
├── 4-data.tex       # (Optional) Variable definitions
└── img/             # Raw source images (PNG, JPG, etc.)

```

### 2. Generate Image Variations

Run the optimizer to see how your diagrams will look on the calculator's 131x80 screen.

```bash
python main.py "path/to/project" --gen-imgs

```

**Result:** The script creates an `img/bmp_options/` folder containing 12 variations of each image and a `preview.png` grid.

> **Tip:** Look at the preview grid and copy the version you like best (e.g., `diagram_02_strong.bmp`) into a new folder named `img/bmp_images/`.

### 3. Full Build

Once your images are selected, generate the final binary:

```bash
python main.py "path/to/project" --gen-all

```

**Result:** A new `HP/` folder is created containing:

* `hp_org.tex`: A backup of your original LaTeX.
* `hp.txt`: The processed, word-wrapped text file.
* **`hp.T49`**: The final binary to be moved to the HP50g.

---

## 🛠 Features

### Variable Injection

Define values in `4-data.tex` using `\newcommand{\VarName}{Value}`. The script automatically replaces placeholders in your source, supporting nested math like `$10^{-3}$`.

### Math-to-Text Conversion

The system translates LaTeX math into readable HP approximations:

* `\frac{a}{b}` becomes `(a)/(b)`.
* `\sqrt{x}` becomes `√(x)`.
* Automatic mapping of Greek letters (α, β, Δ) to the HP50g's internal character set.

### Diagram Optimization

The `DiagramOptimizer` handles the difficult task of making high-res images legible on a 1-bit display:

* **Binarization:** Hard thresholds for crisp diagrams or Floyd-Steinberg dithering for photos.
* **Thickening:** Morphological dilation to ensure thin lines don't disappear during downscaling.
* **Smart Cropping:** Auto-removes white borders to maximize the use of the limited screen space.

### Binary Packaging

The `T49Generator` assembles the final file with the correct `HPHP49-C` headers and binary GROB (Graphics Object) pointers required by the calculator's OS.

---

## 📝 Example Result

If your `hp.tex` contains:
`The result is \(\sqrt{\frac{\alpha}{2}}\)`

The generated `hp.T49` (viewed in TGV) will display as:
`The result is √(α/2)`
