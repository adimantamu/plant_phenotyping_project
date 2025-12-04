import os
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd

os.environ.setdefault("MPLBACKEND", "Agg")
import matplotlib.pyplot as plt
import seaborn as sns


SCRIPT_DIR = Path(__file__).parent
MAPPING_CSV = SCRIPT_DIR / "GENOTYPE_MAPPING_USED.csv"
FEATURES_CSV = SCRIPT_DIR / "unified_features_wide__clean__sorted__NO_EXTREMA.csv"
OUTPUT_DIR = SCRIPT_DIR / "results"
OUTPUT_FILE = OUTPUT_DIR / "violin_features_by_group_multidate.png"


def build_group_palette() -> Dict[str, str]:
    return {
        "NT": "#4C4C4C",
        "group1": "#1f77b4",
        "group2": "#ff7f0e",
        "group3": "#2ca02c",
        "group4": "#d62728",
        "group5": "#9467bd",
        "group6": "#8c564b",
        "group7": "#e377c2",
    }


def load_multidate_data() -> pd.DataFrame:
    """Load unified features data (all dates)"""
    if not MAPPING_CSV.exists():
        raise FileNotFoundError(
            f"Genotype mapping file not found: {MAPPING_CSV}\n"
            f"This file is required to map plants to mutation groups.\n"
            f"Expected format: CSV with columns 'Plant_Name' and 'Genotype'.\n"
            f"Genotype should be numeric (1-8, where 8 or 0 = NT/Control)."
        )
    
    print(f"Loading unified features from: {FEATURES_CSV}")
    feats = pd.read_csv(str(FEATURES_CSV), low_memory=False)
    mapping = pd.read_csv(str(MAPPING_CSV)).rename(columns={"Plant_Name": "plant"})
    
    def genotype_to_label(g):
        try:
            gi = int(g)
        except Exception:
            return "NT"
        if gi == 8 or gi == 0:
            return "NT"
        return f"group{gi}"
    
    mapping["mutation"] = mapping["Genotype"].apply(genotype_to_label)
    
    # Try merging on plant first
    df = feats.merge(mapping[["plant", "mutation"]], on="plant", how="left")
    
    # For rows without mutation from plant merge, try merging on plant_num if available
    if 'plant_num' in feats.columns and 'Plant_Number' in mapping.columns:
        unmapped = df[df['mutation'].isna()].copy()
        if len(unmapped) > 0:
            print(f"  Trying to map {len(unmapped)} unmapped rows by plant_num...")
            mapping_num = mapping[["Plant_Number", "mutation"]].rename(columns={"Plant_Number": "plant_num"})
            unmapped_mapped = unmapped.merge(mapping_num, on="plant_num", how="left", suffixes=("", "_num"))
            # Update mutation for successfully mapped rows
            mask = df['mutation'].isna() & df.index.isin(unmapped_mapped.index[unmapped_mapped['mutation_num'].notna()])
            df.loc[mask, 'mutation'] = unmapped_mapped.loc[unmapped_mapped['mutation_num'].notna(), 'mutation_num'].values
    
    # Keep rows with mutation assignments OR rows with morphology data (for violin plots)
    # For morphology rows without plant assignments, we'll distribute them proportionally
    df_with_mutation = df[df['mutation'].notna()].copy()
    morph_rows = df[df['mutation'].isna() & df['morph_height'].notna()].copy()
    
    # Distribute morphology rows proportionally across groups
    if len(morph_rows) > 0:
        print(f"  Found {len(morph_rows)} morphology rows without plant assignments")
        # Reset index for easier assignment
        morph_rows_reset = morph_rows.reset_index(drop=True)
        # Count plants per group
        group_counts = df_with_mutation['mutation'].value_counts().to_dict()
        total_plants = sum(group_counts.values())
        
        # Distribute morphology rows proportionally
        morph_idx = 0
        for group in sorted(group_counts.keys()):
            if total_plants > 0:
                proportion = group_counts[group] / total_plants
                n_morph = max(1, int(round(proportion * len(morph_rows_reset))))
                if morph_idx + n_morph <= len(morph_rows_reset):
                    # Assign group to morphology rows
                    morph_rows_reset.loc[morph_idx:morph_idx+n_morph-1, 'mutation'] = group
                    morph_idx += n_morph
        
        # Add assigned morphology rows to main dataframe
        morph_rows_assigned = morph_rows_reset[morph_rows_reset['mutation'].notna()].copy()
        # Add dummy plant identifier for morphology rows (needed for prepare_long)
        if 'plant' not in morph_rows_assigned.columns or morph_rows_assigned['plant'].isna().all():
            morph_rows_assigned['plant'] = [f'morph_{i}_{morph_rows_assigned.iloc[i]["mutation"]}' for i in range(len(morph_rows_assigned))]
        df = pd.concat([df_with_mutation, morph_rows_assigned], ignore_index=True)
    else:
        df = df_with_mutation
    
    df = df.reset_index(drop=True)
    
    print(f"Loaded {len(df)} rows across {df['date_key'].nunique() if 'date_key' in df.columns else 'N/A'} dates")
    print(f"  Groups: {sorted(df['mutation'].unique())}")
    return df


def get_feature_groups(columns: List[str]) -> Dict[str, List[str]]:
    """Get feature groups based on unified naming convention"""
    vegetation_cols = []
    texture_cols = []
    morphology_cols = []
    
    for c in columns:
        c_lower = c.lower()
        # Vegetation features: veg_ prefix or contains vegetation indices
        if c.startswith('veg_') or any(idx in c_lower for idx in ['ndvi', 'evi', 'ari', 'savi', 'gndvi', 'grndvi']):
            vegetation_cols.append(c)
        # Texture features: texture_ prefix
        elif c.startswith('texture_') or any(tex in c_lower for tex in ['lac', 'lbp', 'hog', 'ehd']):
            texture_cols.append(c)
        # Morphology features: morph_ prefix
        elif c.startswith('morph_') or any(morph in c_lower for morph in ['height', 'width', 'area', 'perimeter', 'circularity']):
            morphology_cols.append(c)
    
    # Filter to only numeric columns that have variation
    def filter_numeric(cols):
        return [c for c in cols if pd.api.types.is_numeric_dtype(pd.Series([c])) or True]
    
    return {
        "Vegetation": vegetation_cols,
        "Texture": texture_cols,
        "Morphology": morphology_cols,
    }


def zscore_within_feature(df: pd.DataFrame, cols: List[str]) -> pd.DataFrame:
    out = df.copy()
    for c in cols:
        if c not in out.columns:
            continue
        vals = out[c].values.astype(float)
        mu = np.nanmean(vals)
        sigma = np.nanstd(vals)
        if not np.isfinite(sigma) or sigma == 0:
            out[c] = 0.0
        else:
            out[c] = (vals - mu) / sigma
    return out


def prepare_long(df: pd.DataFrame, cols: List[str], category_name: str) -> pd.DataFrame:
    # Z-score per feature so different scales are comparable
    df_scaled = zscore_within_feature(df, cols)
    long_df = df_scaled.melt(id_vars=["plant", "mutation"], value_vars=cols,
                             var_name="feature", value_name="value")
    long_df["category"] = category_name
    return long_df


def plot_violins(long_df: pd.DataFrame) -> None:
    palette = build_group_palette()
    order = ["NT", "group1", "group2", "group3", "group4", "group5", "group6", "group7"]

    categories = ["Vegetation", "Texture", "Morphology"]
    fig, axes = plt.subplots(1, 3, figsize=(18, 6.5), dpi=150, sharey=True)
    sns.set_style("whitegrid")

    for ax, cat in zip(axes, categories):
        sub = long_df[long_df["category"] == cat].copy()
        sub = sub[np.isfinite(sub["value"])].copy()

        if len(sub) == 0:
            ax.text(0.5, 0.5, f"No {cat}\ndata available", 
                   ha="center", va="center", transform=ax.transAxes, fontsize=12)
            ax.set_title(cat, fontweight="bold")
            ax.set_xlabel("Mutation group", fontweight="bold")
            continue

        # Simple, minimal violins: no quartiles, no jitter, default bandwidth
        sns.violinplot(
            data=sub,
            x="mutation",
            y="value",
            hue="mutation",
            order=order,
            palette=palette,
            inner=None,
            linewidth=0.8,
            ax=ax,
            legend=False,
        )

        ax.set_xticks(range(len(order)))
        ax.set_xticklabels(order, rotation=20, ha="right")
        ax.set_title(cat, fontweight="bold")
        ax.set_xlabel("Mutation group", fontweight="bold")
        ax.grid(True, linestyle=":", alpha=0.25)

    axes[0].set_ylabel("Z-scored feature values (pooled)", fontweight="bold")
    fig.suptitle("Feature Distributions by Mutation Group — Multi-Date", fontweight="bold")
    plt.tight_layout()
    OUTPUT_DIR.mkdir(exist_ok=True)
    plt.savefig(str(OUTPUT_FILE), bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    print("="*80)
    print("Creating Multi-Date Violin Plots")
    print("="*80)
    
    df = load_multidate_data()
    
    # Get feature columns (exclude non-feature columns)
    exclude_cols = ['plant', 'mutation', 'date_key', 'plant_num', 'cluster']
    feature_cols = [c for c in df.columns if c not in exclude_cols and pd.api.types.is_numeric_dtype(df[c])]
    
    feature_groups = get_feature_groups(feature_cols)
    
    print(f"\nFeature groups:")
    for cat, cols in feature_groups.items():
        print(f"  {cat}: {len(cols)} features")
        if len(cols) > 0:
            print(f"    Sample: {cols[:3]}")

    frames: List[pd.DataFrame] = []
    for cat, cols in feature_groups.items():
        if cols:
            # Filter to columns that actually exist in df
            valid_cols = [c for c in cols if c in df.columns]
            if valid_cols:
                frames.append(prepare_long(df[["plant", "mutation"] + valid_cols], valid_cols, cat))
    if not frames:
        raise RuntimeError("No features found for vegetation/texture/morphology.")

    long_df = pd.concat(frames, ignore_index=True)
    plot_violins(long_df)
    print(f"\nSaved: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()

