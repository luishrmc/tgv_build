"""
HP50g Character & Formatting Map
================================
Maintains translation dictionaries mapping intermediate Unicode characters
to the HP50g's proprietary single-byte hex values.
"""

HP_HEX_MAP = {
    # Greek & Math Symbols mapped from the corrected WinHP hex dump
    "ν": b"\x04",   # \nu
    "ℵ": b"\x05",   # \aleph
    "Λ": b"\x06",   # \Lambda
    "Γ": b"\x07",   # \Gamma
    "Φ": b"\x08",   # \Phi
    "Ψ": b"\x09",   # \Psi
    "ℬ": b"\x0C",   # \mathcal{B}
    "𝒞": b"\x0E",   # \mathcal{C}
    "𝒟": b"\x0F",   # \mathcal{D}
    "ℰ": b"\x10",   # \mathcal{E}
    "ℱ": b"\x12",   # \mathcal{F}
    "𝒫": b"\x13",   # \mathcal{P}
    "ℜ": b"\x16",   # \Re
    "ξ": b"\x17",   # \xi
    "ℕ": b"\x18",   # \mathbb{N}
    "ℤ": b"\x19",   # \mathbb{Z}
    "ℚ": b"\x1A",   # \mathbb{Q}
    "ℝ": b"\x1B",   # \mathbb{R}
    "ℂ": b"\x1C",   # \mathbb{C}
    "🔟": b"\x1D",  # 10^- (Placeholder emoji for 10^-)
    "⏨": b"\x1F",   # 10^  (Placeholder unicode for 10^)
    "…": b"\x27",   # \ldots (Mapped to 0x27 / standard apostrophe by WinHP)
    # Extended Math & Greek Symbols
    "∠": b"\x80",   # \angle
    "∇": b"\x81",   # \nabla
    "ᶺ": b"\x82",   # special HP caret (to preserve standard ASCII ^ at 0x5E)
    "√": b"\x83",   # \sqrt
    "∫": b"\x84",   # \int
    "Σ": b"\x85",   # \sum
    "▶": b"\x86",   # \blacktriangleright
    "π": b"\x87",   # \pi
    "∂": b"\x88",   # \partial
    "≤": b"\x89",   # \leq
    "≥": b"\x8A",   # \geq
    "≠": b"\x8B",   # \neq
    "α": b"\x8C",   # \alpha
    "→": b"\x8D",   # \rightarrow
    "←": b"\x8E",   # \leftarrow
    "↓": b"\x8F",   # \downarrow
    "↑": b"\x90",   # \uparrow
    "γ": b"\x91",   # \gamma
    "δ": b"\x92",   # \delta
    "ε": b"\x93",   # \epsilon
    "η": b"\x94",   # \eta
    "Θ": b"\x95",   # \Theta
    "λ": b"\x96",   # \lambda
    "ρ": b"\x97",   # \rho
    "σ": b"\x98",   # \sigma
    "τ": b"\x99",   # \tau
    "ω": b"\x9A",   # \omega
    "Δ": b"\x9B",   # \Delta
    "Π": b"\x9C",   # \Pi
    "Ω": b"\x9D",   # \Omega
    "▵": b"\x9E",   # secondary \Delta
    "∞": b"\x9F",   # \infty
    "∥": b"\xA0",   # \parallel
    "≈": b"\xC7",   # \thickapprox
    "∈": b"\xD2",   # \in
    "∉": b"\xD3",   # \notin
    "⊂": b"\xD4",   # \subset
    "∀": b"\xD5",   # \forall
    "⊕": b"\xD6",   # \oplus
    "φ": b"\xD8",   # \phi
    "β": b"\xDF",   # \beta (HP overwrites Latin-1 'ß')
    "⊥": b"\xF2",   # \perp
    "≦": b"\xFE",   # secondary \leq
    "≧": b"\xFF",   # secondary \geq
    # Explicit Latin-1 / Unicode forced mappings
    "±": b"\xB1",   # \pm
    "μ": b"\xB5",   # \mu (Greek mu forced to HP micro sign)
    "·": b"\xB7",   # \cdot
    "×": b"\xD7",   # \times
}