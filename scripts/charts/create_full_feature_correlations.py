#!/usr/bin/env python3
"""
Create full-feature correlation heatmaps (not limited to top-N).

Loads the unified multi-date features, cleans numeric columns, computes the
full Pearson correlation matrix across all retained features, and saves 4 PNGs:
  - correlation_heatmap_all.png             (all features)
  - correlation_heatmap_vegetation.png      (vegetation-only)
  - correlation_heatmap_texture.png         (texture-only)
  - correlation_heatmap_morphology.png      (morphology-only)

Also saves CSV for the full matrix.

Paths align with run_ULTRA_COMPREHENSIVE_multidate_analysis.py outputs.
"""

import os
from pathlib import Path
from typing import List, Dict

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns


SCRIPT_DIR = Path(__file__).parent
FEATURE_CSV = SCRIPT_DIR / "unified_features_wide__clean__sorted__NO_EXTREMA.csv"
OUT_DIR = SCRIPT_DIR / "results" / "correlations"


def log(msg: str) -> None:
    print(msg, flush=True)


def load_and_clean_features() -> pd.DataFrame:
    log(f"Loading features: {FEATURE_CSV}")
    df = pd.read_csv(str(FEATURE_CSV), low_memory=False)

    # Exclude identifiers/non-feature columns consistent with the ULTRA script
    excluded = {"date_key", "date_numeric", "plant", "plant_num", "cluster", "cluster_num", "mutation"}
    candidate_cols: List[str] = [c for c in df.columns if c not in excluded and pd.api.types.is_numeric_dtype(df[c])]

    # Drop columns with excessive missingness or no variation
    kept_cols: List[str] = []
    for col in candidate_cols:
        if df[col].isna().mean() > 0.5:
            continue
        if df[col].nunique(dropna=True) < 2:
            continue
        kept_cols.append(col)

    # Median-impute remaining NaNs
    for col in kept_cols:
        if df[col].isna().any():
            df[col] = df[col].fillna(df[col].median())

    log(f"Retained numeric features: {len(kept_cols)}")
    return df[kept_cols].copy()


def split_feature_groups(columns: List[str]) -> Dict[str, List[str]]:
    """Split feature names into Vegetation, Texture, Morphology by name patterns."""
    veg_keys = ["ndvi", "gndvi", "rdvi", "mcari", "tcari", "savi", "osavi", "evi", "ari", "pvi", "dvi", "ccci", "cire", "msavi", "wdvi", "lci"]
    tex_keys = ["hog", "lbp", "lac", "ehd", "texture_"]
    morph_keys = ["morph_", "height", "width", "area", "perimeter", "circularity", "extent", "solidity", "eccentricity", "equivalent_diameter", "roundness", "bbox", "convex"]

    veg: List[str] = []
    tex: List[str] = []
    morph: List[str] = []

    for c in columns:
        cl = c.lower()
        if any(k in cl for k in veg_keys) or cl.startswith("veg_"):
            veg.append(c)
        elif any(k in cl for k in tex_keys):
            tex.append(c)
        elif any(k in cl for k in morph_keys) or cl.startswith("morph_"):
            morph.append(c)

    return {"Vegetation": veg, "Texture": tex, "Morphology": morph}


def save_fig(path: Path, dpi: int = 300) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    plt.tight_layout()
    plt.savefig(str(path), dpi=dpi, bbox_inches="tight")
    plt.close()
    log(f"Saved: {path}")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Load and prepare data
    X = load_and_clean_features()

    # Compute Pearson correlation across all features
    corr_all = X.corr(method="pearson")

    # Save correlation matrix CSV (all features)
    corr_csv = OUT_DIR / "correlation_matrix_all.csv"
    corr_all.to_csv(corr_csv)
    log(f"Saved: {corr_csv}")

    def triangular_heatmap(corr: pd.DataFrame, title: str, filename: str) -> None:
        if corr.shape[0] < 2:
            log(f"Skip heatmap '{title}': not enough features ({corr.shape[0]})")
            return
        fig, ax = plt.subplots(figsize=(18, 16))
        mask = np.triu(np.ones_like(corr, dtype=bool))
        sns.heatmap(
            corr,
            mask=mask,
            cmap="coolwarm",
            center=0,
            vmin=-1,
            vmax=1,
            square=True,
            linewidths=0.3,
            cbar_kws={"shrink": 0.7},
            ax=ax,
            xticklabels=False,
            yticklabels=False,
        )
        ax.set_title(title, fontsize=16, fontweight="bold")
        save_fig(OUT_DIR / filename)

    # All features heatmap
    triangular_heatmap(corr_all, "Feature Correlation Matrix (All Features)", "correlation_heatmap_all.png")

    # Group-specific heatmaps
    groups = split_feature_groups(list(X.columns))
    veg_cols = groups.get("Vegetation", [])
    tex_cols = groups.get("Texture", [])
    morph_cols = groups.get("Morphology", [])

    if len(veg_cols) >= 2:
        triangular_heatmap(X[veg_cols].corr(), "Feature Correlation (Vegetation)", "correlation_heatmap_vegetation.png")
    else:
        log("Vegetation group has <2 features; skipping vegetation heatmap")

    if len(tex_cols) >= 2:
        triangular_heatmap(X[tex_cols].corr(), "Feature Correlation (Texture)", "correlation_heatmap_texture.png")
    else:
        log("Texture group has <2 features; skipping texture heatmap")

    if len(morph_cols) >= 2:
        triangular_heatmap(X[morph_cols].corr(), "Feature Correlation (Morphology)", "correlation_heatmap_morphology.png")
    else:
        log("Morphology group has <2 features; skipping morphology heatmap")


if __name__ == "__main__":
    main()


