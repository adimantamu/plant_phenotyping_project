import os
from pathlib import Path
from typing import Dict, Tuple

import numpy as np
import pandas as pd

os.environ.setdefault("MPLBACKEND", "Agg")
import matplotlib.pyplot as plt
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.manifold import TSNE
from mpl_toolkits.mplot3d import Axes3D  # noqa: F401 — enables 3D projection


SCRIPT_DIR = Path(__file__).parent
MAPPING_CSV = SCRIPT_DIR / "GENOTYPE_MAPPING_USED.csv"
FEATURES_CSV = SCRIPT_DIR / "unified_features_wide__clean__sorted__NO_EXTREMA.csv"
OUTPUT_DIR = SCRIPT_DIR / "results"

OUTPUT_PCA_2D = OUTPUT_DIR / "pca_2d_multidate.png"
OUTPUT_TSNE_2D = OUTPUT_DIR / "tsne_2d_multidate.png"
OUTPUT_PCA_3D = OUTPUT_DIR / "pca_3d_multidate.png"
OUTPUT_TSNE_3D = OUTPUT_DIR / "tsne_3d_multidate.png"


def build_group_palette() -> Tuple[Dict[str, str], list]:
    # Legend order required: NT, group1, group2, ..., group7
    legend_order = ["NT", "group1", "group2", "group3", "group4", "group5", "group6", "group7"]
    # Distinct colors
    palette = {
        "NT": "#4C4C4C",        # dark gray
        "group1": "#1f77b4",    # blue
        "group2": "#ff7f0e",    # orange
        "group3": "#2ca02c",    # green
        "group4": "#d62728",    # red
        "group5": "#9467bd",    # purple
        "group6": "#8c564b",    # brown
        "group7": "#e377c2",    # pink
    }
    return palette, legend_order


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
    
    # Keep only rows with mutation assignments (exclude morphology rows without plant IDs for PCA/t-SNE)
    df = df[df['mutation'].notna()].reset_index(drop=True)
    
    print(f"Loaded {len(df)} rows across {df['date_key'].nunique() if 'date_key' in df.columns else 'N/A'} dates")
    print(f"  Groups: {sorted(df['mutation'].unique())}")
    return df


def compute_pca_2d(df: pd.DataFrame) -> Tuple[pd.DataFrame, np.ndarray]:
    """Compute 2D PCA"""
    feature_cols = [c for c in df.columns if c not in {"plant", "date_key", "mutation", "plant_num", "cluster"}]
    feature_cols = [c for c in feature_cols if pd.api.types.is_numeric_dtype(df[c])]
    
    X = df[feature_cols].values
    
    # Replace NaN and inf with column means
    col_means = np.nanmean(X, axis=0)
    X = np.where(np.isnan(X), col_means, X)
    X = np.where(np.isinf(X), col_means, X)
    
    # If still NaN, use 0
    X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)
    
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    
    pca = PCA(n_components=2, random_state=42)
    components = pca.fit_transform(X_scaled)
    explained = pca.explained_variance_ratio_
    
    result = pd.DataFrame({
        "pc1": components[:, 0],
        "pc2": components[:, 1],
        "plant": df["plant"].values,
        "mutation": df["mutation"].values,
    })
    return result, explained


def compute_pca_3d(df: pd.DataFrame) -> Tuple[pd.DataFrame, np.ndarray]:
    """Compute 3D PCA"""
    feature_cols = [c for c in df.columns if c not in {"plant", "date_key", "mutation", "plant_num", "cluster"}]
    feature_cols = [c for c in feature_cols if pd.api.types.is_numeric_dtype(df[c])]
    
    X = df[feature_cols].values
    
    # Replace NaN and inf with column means
    col_means = np.nanmean(X, axis=0)
    X = np.where(np.isnan(X), col_means, X)
    X = np.where(np.isinf(X), col_means, X)
    
    # If still NaN, use 0
    X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)
    
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    
    pca = PCA(n_components=3, random_state=42)
    components = pca.fit_transform(X_scaled)
    explained = pca.explained_variance_ratio_
    
    result = pd.DataFrame({
        "pc1": components[:, 0],
        "pc2": components[:, 1],
        "pc3": components[:, 2],
        "plant": df["plant"].values,
        "mutation": df["mutation"].values,
    })
    return result, explained


def compute_tsne_2d(df: pd.DataFrame) -> Tuple[pd.DataFrame, np.ndarray]:
    """Compute 2D t-SNE with explained variance approximation"""
    feature_cols = [c for c in df.columns if c not in {"plant", "date_key", "mutation", "plant_num", "cluster"}]
    feature_cols = [c for c in feature_cols if pd.api.types.is_numeric_dtype(df[c])]
    
    X = df[feature_cols].values
    
    # Replace NaN and inf with column means
    col_means = np.nanmean(X, axis=0)
    X = np.where(np.isnan(X), col_means, X)
    X = np.where(np.isinf(X), col_means, X)
    
    # If still NaN, use 0
    X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)
    
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    
    # Compute PCA first to reduce dimensionality for t-SNE
    pca_pre = PCA(n_components=50, random_state=42)
    X_pca = pca_pre.fit_transform(X_scaled)
    
    tsne = TSNE(n_components=2, random_state=42, perplexity=30)
    components = tsne.fit_transform(X_pca)
    
    # Calculate explained variance for each t-SNE component (approximate)
    # Using variance of each component as proxy
    var1 = np.var(components[:, 0])
    var2 = np.var(components[:, 1])
    total_var = var1 + var2
    explained = np.array([var1 / total_var, var2 / total_var])
    
    result = pd.DataFrame({
        "tsne1": components[:, 0],
        "tsne2": components[:, 1],
        "plant": df["plant"].values,
        "mutation": df["mutation"].values,
    })
    return result, explained


def compute_tsne_3d(df: pd.DataFrame) -> Tuple[pd.DataFrame, np.ndarray]:
    """Compute 3D t-SNE with explained variance approximation"""
    feature_cols = [c for c in df.columns if c not in {"plant", "date_key", "mutation", "plant_num", "cluster"}]
    feature_cols = [c for c in feature_cols if pd.api.types.is_numeric_dtype(df[c])]
    
    X = df[feature_cols].values
    
    # Replace NaN and inf with column means
    col_means = np.nanmean(X, axis=0)
    X = np.where(np.isnan(X), col_means, X)
    X = np.where(np.isinf(X), col_means, X)
    
    # If still NaN, use 0
    X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)
    
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    
    # Compute PCA first to reduce dimensionality for t-SNE
    pca_pre = PCA(n_components=50, random_state=42)
    X_pca = pca_pre.fit_transform(X_scaled)
    
    tsne = TSNE(n_components=3, random_state=42, perplexity=30)
    components = tsne.fit_transform(X_pca)
    
    # Calculate explained variance for each t-SNE component (approximate)
    var1 = np.var(components[:, 0])
    var2 = np.var(components[:, 1])
    var3 = np.var(components[:, 2])
    total_var = var1 + var2 + var3
    explained = np.array([var1 / total_var, var2 / total_var, var3 / total_var])
    
    result = pd.DataFrame({
        "tsne1": components[:, 0],
        "tsne2": components[:, 1],
        "tsne3": components[:, 2],
        "plant": df["plant"].values,
        "mutation": df["mutation"].values,
    })
    return result, explained


def plot_pca_2d(points: pd.DataFrame, explained: np.ndarray) -> None:
    """Plot 2D PCA with colored scatter points (no images)"""
    palette, legend_order = build_group_palette()
    fig, ax = plt.subplots(figsize=(12, 10), dpi=150)
    
    ax.set_xlabel(f"PC1 ({explained[0] * 100:.1f}%)", fontsize=24, fontweight='bold')
    ax.set_ylabel(f"PC2 ({explained[1] * 100:.1f}%)", fontsize=24, fontweight='bold')
    ax.set_title("PCA 2D — Multi-Date", fontsize=28, fontweight='bold')
    
    # Plot points by mutation group
    artists_for_legend = {}
    for mutation in legend_order:
        group_data = points[points["mutation"] == mutation]
        if len(group_data) > 0:
            color = palette.get(mutation, "#7f7f7f")
            scatter = ax.scatter(
                group_data["pc1"],
                group_data["pc2"],
                s=60,
                c=color,
                edgecolors='black',
                linewidths=0.5,
                alpha=0.7,
                label=mutation,
            )
            artists_for_legend[mutation] = scatter
    
    # Legend in required order
    handles = [artists_for_legend[label] for label in legend_order if label in artists_for_legend]
    labels = [label for label in legend_order if label in artists_for_legend]
    legend = ax.legend(
        handles,
        labels,
        title="Mutation Group",
        loc="center left",
        bbox_to_anchor=(1.02, 0.5),
        frameon=True,
        fontsize=20,
        title_fontsize=22,
    )
    # Increase tick label font size
    ax.tick_params(axis='both', which='major', labelsize=20)
    
    ax.grid(True, linestyle=":", alpha=0.3)
    OUTPUT_DIR.mkdir(exist_ok=True)
    plt.savefig(str(OUTPUT_PCA_2D), bbox_inches="tight", dpi=150)
    plt.close(fig)
    print(f"Saved: {OUTPUT_PCA_2D}")


def plot_pca_3d(points3: pd.DataFrame, explained: np.ndarray) -> None:
    """Plot 3D PCA with colored scatter points (no images)"""
    palette, legend_order = build_group_palette()
    fig = plt.figure(figsize=(14, 10), dpi=150)
    ax = fig.add_subplot(111, projection='3d')
    
    ax.set_xlabel(f"PC1 ({explained[0] * 100:.1f}%)", fontsize=12, fontweight='bold')
    ax.set_ylabel(f"PC2 ({explained[1] * 100:.1f}%)", fontsize=12, fontweight='bold')
    ax.set_zlabel(f"PC3 ({explained[2] * 100:.1f}%)", fontsize=12, fontweight='bold')
    ax.set_title("PCA 3D — Multi-Date", fontsize=14, fontweight='bold')
    
    # Plot points by mutation group
    artists_for_legend = {}
    for mutation in legend_order:
        group_data = points3[points3["mutation"] == mutation]
        if len(group_data) > 0:
            color = palette.get(mutation, "#7f7f7f")
            scatter = ax.scatter(
                group_data["pc1"],
                group_data["pc2"],
                group_data["pc3"],
                s=40,
                c=color,
                edgecolors='black',
                linewidths=0.3,
                alpha=0.7,
                label=mutation,
            )
            artists_for_legend[mutation] = scatter
    
    # Legend
    handles = [artists_for_legend[label] for label in legend_order if label in artists_for_legend]
    labels = [label for label in legend_order if label in artists_for_legend]
    legend = ax.legend(handles, labels, title="Mutation Group", loc="center left", bbox_to_anchor=(1.02, 0.5), frameon=True, fontsize=10, title_fontsize=11)
    # Set tick label font size
    ax.tick_params(axis='both', which='major', labelsize=10)
    
    OUTPUT_DIR.mkdir(exist_ok=True)
    plt.tight_layout()
    plt.savefig(str(OUTPUT_PCA_3D), bbox_inches="tight", dpi=150)
    plt.close(fig)
    print(f"Saved: {OUTPUT_PCA_3D}")


def plot_tsne_2d(points: pd.DataFrame, explained: np.ndarray) -> None:
    """Plot 2D t-SNE with colored scatter points (no images)"""
    palette, legend_order = build_group_palette()
    fig, ax = plt.subplots(figsize=(12, 10), dpi=150)
    
    ax.set_xlabel(f"t-SNE 1 ({explained[0] * 100:.1f}%)", fontsize=24, fontweight='bold')
    ax.set_ylabel(f"t-SNE 2 ({explained[1] * 100:.1f}%)", fontsize=24, fontweight='bold')
    ax.set_title("t-SNE 2D — Multi-Date", fontsize=28, fontweight='bold')
    
    # Plot points by mutation group
    artists_for_legend = {}
    for mutation in legend_order:
        group_data = points[points["mutation"] == mutation]
        if len(group_data) > 0:
            color = palette.get(mutation, "#7f7f7f")
            scatter = ax.scatter(
                group_data["tsne1"],
                group_data["tsne2"],
                s=60,
                c=color,
                edgecolors='black',
                linewidths=0.5,
                alpha=0.7,
                label=mutation,
            )
            artists_for_legend[mutation] = scatter
    
    # Legend in required order
    handles = [artists_for_legend[label] for label in legend_order if label in artists_for_legend]
    labels = [label for label in legend_order if label in artists_for_legend]
    legend = ax.legend(
        handles,
        labels,
        title="Mutation Group",
        loc="center left",
        bbox_to_anchor=(1.02, 0.5),
        frameon=True,
        fontsize=20,
        title_fontsize=22,
    )
    # Increase tick label font size
    ax.tick_params(axis='both', which='major', labelsize=20)
    
    ax.grid(True, linestyle=":", alpha=0.3)
    OUTPUT_DIR.mkdir(exist_ok=True)
    plt.savefig(str(OUTPUT_TSNE_2D), bbox_inches="tight", dpi=150)
    plt.close(fig)
    print(f"Saved: {OUTPUT_TSNE_2D}")


def plot_tsne_3d(points3: pd.DataFrame, explained: np.ndarray) -> None:
    """Plot 3D t-SNE with colored scatter points (no images)"""
    palette, legend_order = build_group_palette()
    fig = plt.figure(figsize=(14, 10), dpi=150)
    ax = fig.add_subplot(111, projection='3d')
    
    ax.set_xlabel(f"t-SNE 1 ({explained[0] * 100:.1f}%)", fontsize=12, fontweight='bold')
    ax.set_ylabel(f"t-SNE 2 ({explained[1] * 100:.1f}%)", fontsize=12, fontweight='bold')
    ax.set_zlabel(f"t-SNE 3 ({explained[2] * 100:.1f}%)", fontsize=12, fontweight='bold')
    ax.set_title("t-SNE 3D — Multi-Date", fontsize=14, fontweight='bold')
    
    # Plot points by mutation group
    artists_for_legend = {}
    for mutation in legend_order:
        group_data = points3[points3["mutation"] == mutation]
        if len(group_data) > 0:
            color = palette.get(mutation, "#7f7f7f")
            scatter = ax.scatter(
                group_data["tsne1"],
                group_data["tsne2"],
                group_data["tsne3"],
                s=40,
                c=color,
                edgecolors='black',
                linewidths=0.3,
                alpha=0.7,
                label=mutation,
            )
            artists_for_legend[mutation] = scatter
    
    # Legend
    handles = [artists_for_legend[label] for label in legend_order if label in artists_for_legend]
    labels = [label for label in legend_order if label in artists_for_legend]
    legend = ax.legend(handles, labels, title="Mutation Group", loc="center left", bbox_to_anchor=(1.02, 0.5), frameon=True, fontsize=10, title_fontsize=11)
    # Set tick label font size
    ax.tick_params(axis='both', which='major', labelsize=10)
    
    OUTPUT_DIR.mkdir(exist_ok=True)
    plt.tight_layout()
    plt.savefig(str(OUTPUT_TSNE_3D), bbox_inches="tight", dpi=150)
    plt.close(fig)
    print(f"Saved: {OUTPUT_TSNE_3D}")


def main() -> None:
    print("="*80)
    print("Creating Multi-Date PCA and t-SNE Plots (Scatter Points Only)")
    print("="*80)
    
    df = load_multidate_data()
    
    # 2D PCA
    print("\nComputing 2D PCA...")
    pca2_points, explained2 = compute_pca_2d(df)
    plot_pca_2d(pca2_points, explained2)
    
    # 3D PCA
    print("\nComputing 3D PCA...")
    pca3_points, explained3 = compute_pca_3d(df)
    plot_pca_3d(pca3_points, explained3)
    
    # 2D t-SNE
    print("\nComputing 2D t-SNE...")
    tsne2_points, tsne_var2 = compute_tsne_2d(df)
    plot_tsne_2d(tsne2_points, tsne_var2)
    
    # 3D t-SNE
    print("\nComputing 3D t-SNE...")
    tsne3_points, tsne_var3 = compute_tsne_3d(df)
    plot_tsne_3d(tsne3_points, tsne_var3)
    
    print("\n" + "="*80)
    print("All plots created successfully!")
    print("="*80)


if __name__ == "__main__":
    main()

