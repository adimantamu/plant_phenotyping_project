#!/usr/bin/env python3
"""
Create nested pie charts showing:
1. Mutation group distribution (outer pie)
2. Feature category distribution (inner pie)
"""

import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path

# Set matplotlib backend
import matplotlib
matplotlib.use('Agg')

def load_and_prepare_data():
    """Load the feature data and genotype mapping"""
    print("Loading feature data...")
    script_dir = Path(__file__).parent
    feature_file = script_dir / "unified_features_wide__clean__sorted__NO_EXTREMA.csv"
    genotype_file = script_dir / "GENOTYPE_MAPPING_USED.csv"
    
    if not genotype_file.exists():
        raise FileNotFoundError(
            f"Genotype mapping file not found: {genotype_file}\n"
            f"This file is required to map plants to mutation groups.\n"
            f"Expected format: CSV with columns 'Plant_Name' and 'Genotype'.\n"
            f"Genotype should be numeric (1-8, where 8 = Control)."
        )
    
    df_features = pd.read_csv(str(feature_file), low_memory=False)
    df_genotype = pd.read_csv(str(genotype_file))
    
    # Merge data
    df = df_features.merge(df_genotype, left_on='plant', right_on='Plant_Name', how='left')
    
    # Create mutation group mapping (simplified labels)
    mutation_mapping = {
        1: 'Group 1',
        2: 'Group 2', 
        3: 'Group 3',
        4: 'Group 4',
        5: 'Group 5',
        6: 'Group 6',
        7: 'Group 7',
        8: 'Control'
    }
    
    df['Mutation_Group'] = df['Genotype'].map(mutation_mapping)
    
    return df

def create_nested_pie_charts(df):
    """Create nested pie charts showing mutation groups and feature categories"""
    print("Creating nested pie charts...")
    
    # Calculate mutation group distribution
    group_counts = df['Mutation_Group'].value_counts()
    
    # Calculate feature category distribution
    exclude_columns = ['date_key', 'plant', 'Plant_Number', 'Plant_Name', 'Genotype', 'CSV_Row', 'Mutation_Group']
    all_features = [col for col in df.columns if col not in exclude_columns]
    
    feature_categories = {
        'Texture': 0,
        'Vegetation': 0,
        'Morphology': 0,
        'Other': 0
    }
    
    for feature in all_features:
        if feature.startswith('texture.'):
            feature_categories['Texture'] += 1
        elif feature.startswith('vegetation.'):
            feature_categories['Vegetation'] += 1
        elif feature.startswith('morphology.'):
            feature_categories['Morphology'] += 1
        else:
            feature_categories['Other'] += 1
    
    # Remove 'Other' category if it's empty
    if feature_categories['Other'] == 0:
        del feature_categories['Other']
    
    print(f"Feature category distribution:")
    for category, count in feature_categories.items():
        print(f"  {category}: {count} features")
    
    # Create the nested pie chart
    fig, ax = plt.subplots(figsize=(14, 10))
    
    # Define colors
    group_colors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', '#FFEAA7', 
                    '#DDA0DD', '#98D8C8', '#F7DC6F']
    
    category_colors = ['#E74C3C', '#27AE60', '#3498DB', '#F39C12']
    
    # Create outer pie (mutation groups)
    outer_wedges, outer_texts, outer_autotexts = ax.pie(
        group_counts.values,
        labels=group_counts.index,
        autopct='%1.1f%%',
        colors=group_colors[:len(group_counts)],
        startangle=90,
        textprops={'fontsize': 11, 'fontweight': 'bold'},
        radius=1.0,
        pctdistance=0.85
    )
    
    # Create inner pie (feature categories)
    inner_wedges, inner_texts, inner_autotexts = ax.pie(
        list(feature_categories.values()),
        labels=list(feature_categories.keys()),
        autopct='%1.1f%%',
        colors=category_colors[:len(feature_categories)],
        startangle=90,
        textprops={'fontsize': 10, 'fontweight': 'bold'},
        radius=0.6,
        pctdistance=0.8
    )
    
    # Enhance the appearance
    ax.set_title('Nested Pie Chart: Mutation Groups & Feature Categories\n' + 
                 f'Outer: Mutation Groups ({len(df)} plants) | Inner: Feature Categories ({sum(feature_categories.values())} features)', 
                 fontsize=16, fontweight='bold', pad=20)
    
    # Make percentage text bold and white
    for autotext in outer_autotexts:
        autotext.set_color('white')
        autotext.set_fontweight('bold')
        autotext.set_fontsize(10)
    
    for autotext in inner_autotexts:
        autotext.set_color('white')
        autotext.set_fontweight('bold')
        autotext.set_fontsize(9)
    
    # Add legends
    legend1 = ax.legend(outer_wedges, 
                       [f'{label}: {count} plants' for label, count in zip(group_counts.index, group_counts.values)],
                       title="Mutation Groups",
                       loc="upper left",
                       bbox_to_anchor=(1.05, 1))
    
    legend2 = ax.legend(inner_wedges,
                       [f'{label}: {count} features' for label, count in zip(feature_categories.keys(), feature_categories.values())],
                       title="Feature Categories",
                       loc="lower left",
                       bbox_to_anchor=(1.05, 1))
    
    # Add both legends to the plot
    ax.add_artist(legend1)
    ax.add_artist(legend2)
    
    plt.tight_layout()
    output_dir = Path(__file__).parent / "results"
    output_dir.mkdir(exist_ok=True)
    plt.savefig(output_dir / 'nested_pie_chart_mutation_and_features.png', 
                dpi=300, bbox_inches='tight')
    plt.close()
    
    print("✓ Nested pie chart saved: nested_pie_chart_mutation_and_features.png")

def create_side_by_side_pie_charts(df):
    """Create side-by-side pie charts for better comparison"""
    print("Creating side-by-side pie charts...")
    
    # Calculate mutation group distribution
    group_counts = df['Mutation_Group'].value_counts()
    
    # Calculate feature category distribution
    exclude_columns = ['date_key', 'plant', 'Plant_Number', 'Plant_Name', 'Genotype', 'CSV_Row', 'Mutation_Group']
    all_features = [col for col in df.columns if col not in exclude_columns]
    
    feature_categories = {
        'Texture': 0,
        'Vegetation': 0,
        'Morphology': 0,
        'Other': 0
    }
    
    for feature in all_features:
        if feature.startswith('texture.'):
            feature_categories['Texture'] += 1
        elif feature.startswith('vegetation.'):
            feature_categories['Vegetation'] += 1
        elif feature.startswith('morphology.'):
            feature_categories['Morphology'] += 1
        else:
            feature_categories['Other'] += 1
    
    # Remove 'Other' category if it's empty
    if feature_categories['Other'] == 0:
        del feature_categories['Other']
    
    # Create side-by-side pie charts
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 8))
    
    # Define colors
    group_colors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', '#FFEAA7', 
                    '#DDA0DD', '#98D8C8', '#F7DC6F']
    
    category_colors = ['#E74C3C', '#27AE60', '#3498DB', '#F39C12']
    
    # Left pie chart - Mutation groups
    wedges1, texts1, autotexts1 = ax1.pie(
        group_counts.values,
        labels=group_counts.index,
        autopct='%1.1f%%',
        colors=group_colors[:len(group_counts)],
        startangle=90,
        textprops={'fontsize': 11, 'fontweight': 'bold'}
    )
    
    ax1.set_title(f'Mutation Groups Distribution\n({len(df)} plants)', 
                  fontsize=14, fontweight='bold', pad=20)
    
    # Right pie chart - Feature categories
    wedges2, texts2, autotexts2 = ax2.pie(
        list(feature_categories.values()),
        labels=list(feature_categories.keys()),
        autopct='%1.1f%%',
        colors=category_colors[:len(feature_categories)],
        startangle=90,
        textprops={'fontsize': 11, 'fontweight': 'bold'}
    )
    
    ax2.set_title(f'Feature Categories Distribution\n({sum(feature_categories.values())} features)', 
                  fontsize=14, fontweight='bold', pad=20)
    
    # Make percentage text bold and white
    for autotext in autotexts1:
        autotext.set_color('white')
        autotext.set_fontweight('bold')
        autotext.set_fontsize(10)
    
    for autotext in autotexts2:
        autotext.set_color('white')
        autotext.set_fontweight('bold')
        autotext.set_fontsize(10)
    
    # Add simplified legend (lower left of left chart)
    ax1.legend(wedges1, 
              [f'{label}' for label in group_counts.index],
              title="Mutation Groups",
              loc="lower left",
              bbox_to_anchor=(0.0, 0.0))
    
    ax2.legend(wedges2,
              [f'{label}' for label in feature_categories.keys()],
              title="Feature Categories",
              loc="lower left",
              bbox_to_anchor=(0.0, 0.0),
              ncol=1,
              frameon=True)
    
    plt.tight_layout()
    output_dir = Path(__file__).parent / "results"
    output_dir.mkdir(exist_ok=True)
    plt.savefig(output_dir / 'side_by_side_pie_charts.png', 
                dpi=300, bbox_inches='tight')
    plt.close()
    
    print("✓ Side-by-side pie charts saved: side_by_side_pie_charts.png")

def print_distribution_summary(df):
    """Print summary of distributions"""
    print("\n" + "="*60)
    print("DISTRIBUTION ANALYSIS SUMMARY")
    print("="*60)
    
    # Mutation group distribution
    group_counts = df['Mutation_Group'].value_counts()
    print(f"\nMutation Groups Distribution ({len(df)} plants):")
    for group, count in group_counts.items():
        percentage = (count / len(df)) * 100
        print(f"  {group}: {count} plants ({percentage:.1f}%)")
    
    # Feature category distribution
    exclude_columns = ['date_key', 'plant', 'Plant_Number', 'Plant_Name', 'Genotype', 'CSV_Row', 'Mutation_Group']
    all_features = [col for col in df.columns if col not in exclude_columns]
    
    feature_categories = {
        'Texture': 0,
        'Vegetation': 0,
        'Morphology': 0,
        'Other': 0
    }
    
    for feature in all_features:
        if feature.startswith('texture.'):
            feature_categories['Texture'] += 1
        elif feature.startswith('vegetation.'):
            feature_categories['Vegetation'] += 1
        elif feature.startswith('morphology.'):
            feature_categories['Morphology'] += 1
        else:
            feature_categories['Other'] += 1
    
    # Remove 'Other' category if it's empty
    if feature_categories['Other'] == 0:
        del feature_categories['Other']
    
    total_features = sum(feature_categories.values())
    print(f"\nFeature Categories Distribution ({total_features} features):")
    for category, count in feature_categories.items():
        percentage = (count / total_features) * 100
        print(f"  {category}: {count} features ({percentage:.1f}%)")
    
    print("\n" + "="*60)

def main():
    """Main function to create pie charts"""
    try:
        print("Starting pie chart generation...")
        df = load_and_prepare_data()
        
        create_nested_pie_charts(df)
        create_side_by_side_pie_charts(df)
        
        print_distribution_summary(df)
        
        output_dir = Path(__file__).parent / "results"
        print("\n" + "="*60)
        print("PIE CHARTS CREATED SUCCESSFULLY!")
        print("="*60)
        print(f"Files saved in: {output_dir}")
        print("  - nested_pie_chart_mutation_and_features.png")
        print("  - side_by_side_pie_charts.png")
        
    except Exception as e:
        print(f"Error occurred: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
