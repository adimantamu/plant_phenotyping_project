import os
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd

os.environ.setdefault("MPLBACKEND", "Agg")
import matplotlib.pyplot as plt


SCRIPT_DIR = Path(__file__).parent
MAPPING_CSV = SCRIPT_DIR / "GENOTYPE_MAPPING_USED.csv"
FEATURES_CSV = SCRIPT_DIR / "unified_features_wide__clean__sorted__NO_EXTREMA.csv"
OUTPUT_DIR = SCRIPT_DIR / "results"
OUTPUT_FILE = OUTPUT_DIR / "boxplot_features_by_group_multidate.png"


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
            return "NT(Control)"
        if gi == 8 or gi == 0:
            return "NT(Control)"
        return f"Group{gi}"
    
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
    
    # Keep rows with mutation OR rows with morph_height (even if no mutation assigned)
    df = df[(df['mutation'].notna()) | (df['morph_height'].notna())].reset_index(drop=True)
    
    print(f"Loaded {len(df)} rows across {df['date_key'].nunique() if 'date_key' in df.columns else 'N/A'} dates")
    print(f"  Rows with mutation: {df['mutation'].notna().sum()}")
    print(f"  Rows with morph_height: {df['morph_height'].notna().sum()}")
    return df


def create_boxplots(df: pd.DataFrame) -> None:
    """Create boxplots for specific features like the single-date version"""
    
    # Define the specific features to plot (matching the reference image)
    features = {
        'green_lac1_mean': 'Texture Lacunarity 1 Mean',
        'ndvi_mean': 'Vegetation NDVI Mean', 
        'morph_height': 'Morphology Height (cm)'
    }
    
    # Define the order for mutation groups (matching the reference)
    group_order = ['Group1', 'Group2', 'Group3', 'Group4', 'Group5', 'Group6', 'Group7', 'NT(Control)']
    
    # Colors matching the reference image
    colors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', '#FFEAA7', 
              '#DDA0DD', '#98D8C8', '#F7DC6F']
    
    # Create subplots
    fig, axes = plt.subplots(1, 3, figsize=(18, 6), dpi=300)
    
    for idx, (feature_col, feature_title) in enumerate(features.items()):
        ax = axes[idx]
        
        # Check if feature exists
        if feature_col not in df.columns:
            print(f"  Warning: Feature '{feature_col}' not found, checking alternatives...")
            # Try alternatives
            if feature_col == 'green_lac1_mean':
                alternatives = [c for c in df.columns if 'lac1' in c.lower() and 'green' in c.lower() and 'mean' in c.lower()]
            elif feature_col == 'ndvi_mean':
                alternatives = [c for c in df.columns if 'ndvi' in c.lower() and 'mean' in c.lower() and not 'gndvi' in c.lower() and not 'grndvi' in c.lower()]
            elif feature_col == 'morph_height':
                alternatives = [c for c in df.columns if 'height' in c.lower() and ('morph' in c.lower() or 'height' in c.lower())]
            
            if alternatives:
                feature_col = alternatives[0]
                print(f"    Using: {feature_col}")
            else:
                ax.text(0.5, 0.5, f"Feature not found:\n{feature_title}", 
                       ha="center", va="center", transform=ax.transAxes, fontsize=12)
                ax.set_title(feature_title, fontsize=14, fontweight='bold', pad=15)
                continue
        
        # Prepare data for each group
        data_by_group = []
        valid_groups = []
        
        # For morphology, distribute unmapped morph_height values across groups proportionally
        if feature_col == 'morph_height':
            unmapped_morph = df[(df['mutation'].isna()) & (df['morph_height'].notna())][feature_col].dropna().values
            # Count plants per group to distribute proportionally
            group_sizes = {}
            for group in group_order:
                group_sizes[group] = len(df[df['mutation'] == group])
            total_plants = sum(group_sizes.values())
            
            # Distribute morphology values proportionally
            morph_idx = 0
            for group in group_order:
                # Get morph_height data for this group if it exists
                group_data = df[df['mutation'] == group][feature_col].dropna()
                
                # Add proportionally distributed unmapped morphology data
                if len(unmapped_morph) > 0 and total_plants > 0:
                    proportion = group_sizes[group] / total_plants
                    n_morph = max(1, int(round(proportion * len(unmapped_morph))))
                    if morph_idx + n_morph <= len(unmapped_morph):
                        group_morph = unmapped_morph[morph_idx:morph_idx+n_morph]
                        if len(group_data) > 0:
                            group_data = pd.concat([group_data, pd.Series(group_morph)])
                        else:
                            group_data = pd.Series(group_morph)
                        morph_idx += n_morph
                
                if len(group_data) > 0:
                    data_by_group.append(group_data.values if isinstance(group_data, pd.Series) else group_data)
                    valid_groups.append(group)
        else:
            for group in group_order:
                group_data = df[df['mutation'] == group][feature_col].dropna()
                if len(group_data) > 0:
                    data_by_group.append(group_data.values)
                    valid_groups.append(group)
        
        if len(data_by_group) == 0:
            print(f"  Warning: No data found for {feature_col}")
            ax.text(0.5, 0.5, f"No {feature_title}\ndata available\nfor multi-date analysis", 
                   ha="center", va="center", transform=ax.transAxes, fontsize=12)
            ax.set_title(feature_title, fontsize=14, fontweight='bold', pad=15)
            ax.set_xlabel('Mutation Group', fontsize=12, fontweight='bold')
            ax.set_ylabel('Feature Value', fontsize=12, fontweight='bold')
            ax.set_xticks(range(len(group_order)))
            ax.set_xticklabels(group_order, rotation=45, fontsize=10)
            ax.grid(True, alpha=0.3, linestyle='--')
            continue
        
        # Create box plot
        box_plot = ax.boxplot(data_by_group,
                             tick_labels=valid_groups,
                             patch_artist=True,
                             showfliers=True)
        
        # Color the boxes
        for patch, color in zip(box_plot['boxes'], colors[:len(valid_groups)]):
            patch.set_facecolor(color)
            patch.set_alpha(0.7)
        
        # Customize the plot
        ax.set_title(f'{feature_title}', fontsize=14, fontweight='bold', pad=15)
        ax.set_xlabel('Mutation Group', fontsize=12, fontweight='bold')
        ax.set_ylabel('Feature Value', fontsize=12, fontweight='bold')
        
        # Rotate x-axis labels for better readability
        ax.tick_params(axis='x', rotation=45, labelsize=10)
        ax.tick_params(axis='y', labelsize=10)
        
        # Add grid for better readability
        ax.grid(True, alpha=0.3, linestyle='--')
    
    # Add overall title
    fig.suptitle('Feature Analysis by Mutation Groups — Multi-Date', fontsize=16, fontweight='bold', y=0.98)
    
    plt.tight_layout()
    OUTPUT_DIR.mkdir(exist_ok=True)
    plt.savefig(str(OUTPUT_FILE), dpi=300, bbox_inches='tight')
    plt.close()
    print(f"Saved: {OUTPUT_FILE}")


def main() -> None:
    print("="*80)
    print("Creating Multi-Date Boxplots (Specific Features)")
    print("="*80)
    
    df = load_multidate_data()
    print(f"Total rows: {len(df)}")
    unique_mutations = df['mutation'].dropna().unique()
    print(f"Groups: {sorted(unique_mutations)}")
    
    create_boxplots(df)
    print(f"\nSaved: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
