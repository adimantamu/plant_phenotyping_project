#!/usr/bin/env python3
"""
SQLite Database Population Script

This script populates the SQLite database (local_plant_dev.db) with plant analysis data
from CSV files. It uses the same database configuration as the Analyze_plant.py script.

Usage:
    python3 populate_db_sqlite.py

Optional examples:
    python3 populate_db_sqlite.py --species Corn
    python3 populate_db_sqlite.py --species Sorghum --csv-path /path/to/veg.csv --morphology-path /path/to/morph.csv
"""

import os
import re
import argparse
from datetime import datetime
from pathlib import Path
import pandas as pd
import sys
from typing import Optional, Tuple

# Get the current directory and add the parent directory to Python path
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir)
sys.path.insert(0, project_root)

from backend.db.models import (
    Plant,
    ProcessedData,
    VegetationIndexTimeline,
    TextureTimeline,
    MorphologyTimeline,
    VEGETATION_INDICES,
    TEXTURE_FEATURES
)
from backend.db.database import SessionLocal, create_db_and_tables

# Add these constants at the top
S3_BUCKET = "plant-analysis-data"
S3_REGION = "us-east-2"
S3_BASE_URL = f"https://{S3_BUCKET}.s3.{S3_REGION}.amazonaws.com"

def parse_plant_id(raw_id):
    """Parse plant ID from various formats."""
    # Example formats: 2025_01_13_plant12_frame9, plant1_frame8, Image_1
    patterns = [
        r"(\d{4})_(\d{2})_(\d{2})_(plant\d+)_frame(\d+)",  # 2025_01_13_plant12_frame9
        r"(plant\d+)_frame(\d+)",  # plant1_frame8
        r"Image_(\d+)",  # Image_1
        r"(plant\d+)_(\d+)",  # plant1_1
    ]
    
    for pattern in patterns:
        match = re.match(pattern, raw_id)
        if match:
            groups = match.groups()
            if len(groups) == 5:  # Full date format
                year, month, day, plant_id, frame = groups
                date_str = f"{year}-{month}-{day}"
                return plant_id, date_str, frame
            elif len(groups) == 2:  # Simple format
                plant_id, frame = groups
                # Use a default date if not provided
                date_str = "2024-01-01"  # Default date
                return plant_id, date_str, frame
            elif len(groups) == 1:  # Image_N format
                frame = groups[0]
                plant_id = "plant1"  # Default plant
                date_str = "2024-01-01"  # Default date
                return plant_id, date_str, frame
    
    raise ValueError(f"Invalid plant_id format: {raw_id}")

def extract_vegetation_features(row, veg_cols):
    """
    Extract vegetation features and organize them by index type and statistic.
    """
    stat_identifiers = ['_mean', '_std', '_max', '_min', '_median', '_q25', '_q75', '_nan_fraction']
    organized_features = {}
    
    for col in veg_cols:
        if col in row and col != 'plant_id':
            base_index = None
            stat_type = None
            
            for stat in stat_identifiers:
                if col.endswith(stat):
                    base_index = col[:-len(stat)]
                    stat_type = stat[1:]
                    break
            
            if base_index is None:
                base_index = col
                stat_type = 'raw'
            
            if base_index not in organized_features:
                organized_features[base_index] = {}
            
            organized_features[base_index][stat_type] = row[col]
    
    return organized_features

def extract_texture_features(row, texture_cols):
    """
    Extract texture features and organize them by band and texture type.
    """
    stat_identifiers = ['_mean', '_std', '_max', '_min', '_median', '_q25', '_q75', '_nan_fraction']
    texture_types = ['orig','lbp', 'hog', 'lac1', 'lac2', 'lac3']
    organized_features = {}
    
    for col in texture_cols:
        if col in row and col != 'plant_id':
            parts = col.split('_')
            if len(parts) >= 3:
                texture_type = None
                stat_type = None
                band_parts = []
                
                for i, part in enumerate(parts):
                    if part in texture_types:
                        texture_type = part
                        band_parts = parts[:i]
                        remaining_parts = parts[i+1:]
                        break
                
                if texture_type and remaining_parts:
                    band = '_'.join(band_parts)
                    stat_suffix = '_'.join(remaining_parts)
                    for stat in stat_identifiers:
                        if stat_suffix == stat[1:]:
                            stat_type = stat[1:]
                            break
                    
                    if stat_type:
                        if band not in organized_features:
                            organized_features[band] = {}
                        if texture_type not in organized_features[band]:
                            organized_features[band][texture_type] = {}
                        organized_features[band][texture_type][stat_type] = row[col]
    
    return organized_features

def extract_morphology_features(row):
    """
    Extract morphology features from a row of morphology data.
    """
    morphology_features = {}
    
    # Size-related features (scalar values)
    size_fields = [
        'size_area', 'size_convex_hull_area', 'size_solidity', 'size_perimeter',
        'size_width', 'size_height', 'size_longest_path', 'size_ellipse_major_axis',
        'size_ellipse_minor_axis', 'size_ellipse_angle', 'size_ellipse_eccentricity',
        'size_num_leaves', 'size_num_branches'
    ]
    
    for field in size_fields:
        if field in row and pd.notna(row[field]):
            morphology_features[field] = row[field]
    
    # Center coordinates (parse from string format)
    if 'size_center_of_mass' in row and pd.notna(row['size_center_of_mass']):
        try:
            coords_str = row['size_center_of_mass'].strip('()')
            x, y = map(float, coords_str.split(', '))
            morphology_features['size_center_of_mass'] = {"x": x, "y": y}
        except:
            morphology_features['size_center_of_mass'] = {"x": 0.0, "y": 0.0}
    
    if 'size_ellipse_center' in row and pd.notna(row['size_ellipse_center']):
        try:
            coords_str = row['size_ellipse_center'].strip('()')
            x, y = map(float, coords_str.split(', '))
            morphology_features['size_ellipse_center'] = {"x": x, "y": y}
        except:
            morphology_features['size_ellipse_center'] = {"x": 0.0, "y": 0.0}
    
    # Convex hull vertices (parse from string format)
    if 'size_convex_hull_vertices' in row and pd.notna(row['size_convex_hull_vertices']):
        try:
            vertices_str = row['size_convex_hull_vertices']
            vertices = []
            if vertices_str and vertices_str != '':
                vertex_pairs = vertices_str.split('; ')
                for pair in vertex_pairs:
                    if pair.strip():
                        coords_str = pair.strip('()')
                        x, y = map(float, coords_str.split(', '))
                        vertices.append({"x": x, "y": y})
            morphology_features['size_convex_hull_vertices'] = vertices
        except:
            morphology_features['size_convex_hull_vertices'] = []
    
    # Branch points (parse from string format)
    if 'morph_branch_pts' in row and pd.notna(row['morph_branch_pts']):
        try:
            branch_str = row['morph_branch_pts']
            branch_points = []
            if branch_str and branch_str != '':
                point_pairs = branch_str.split('; ')
                for pair in point_pairs:
                    if pair.strip():
                        coords_str = pair.strip('()')
                        x, y = map(float, coords_str.split(', '))
                        branch_points.append({"x": x, "y": y})
            morphology_features['morph_branch_pts'] = branch_points
        except:
            morphology_features['morph_branch_pts'] = []
    
    # Tip points (parse from string format)
    if 'morph_tips' in row and pd.notna(row['morph_tips']):
        try:
            tips_str = row['morph_tips']
            tip_points = []
            if tips_str and tips_str != '':
                point_pairs = tips_str.split('; ')
                for pair in point_pairs:
                    if pair.strip():
                        coords_str = pair.strip('()')
                        x, y = map(float, coords_str.split(', '))
                        tip_points.append({"x": x, "y": y})
            morphology_features['morph_tips'] = tip_points
        except:
            morphology_features['morph_tips'] = []
    
    # Segment data (parse from string format)
    segment_fields = [
        'morph_segment_path_length', 'morph_segment_eu_length', 'morph_segment_curvature',
        'morph_segment_angle', 'morph_segment_tangent_angle', 'morph_segment_insertion_angle'
    ]
    
    for field in segment_fields:
        if field in row and pd.notna(row[field]):
            try:
                values_str = row[field]
                values = []
                if values_str and values_str != '':
                    value_list = values_str.split('; ')
                    for val in value_list:
                        if val.strip():
                            values.append(float(val.strip()))
                morphology_features[field] = values
            except:
                morphology_features[field] = []
    
    return morphology_features

def resolve_csv_paths(
    species: str,
    csv_path: Optional[str],
    morphology_path: Optional[str],
    resources_dir: Path
) -> Tuple[Path, Path, str]:
    """Determine vegetation/texture and morphology CSV paths for the given species."""
    species_clean = species.strip()
    if not species_clean:
        raise ValueError("Species name cannot be empty")
    species_prefix = species_clean[0].upper() + species_clean[1:]

    if csv_path:
        veg_path = Path(csv_path)
    else:
        veg_candidate = resources_dir / f"{species_prefix}_veg_texture_combined.csv"
        veg_path = veg_candidate if veg_candidate.exists() else None

    morph_path: Optional[Path] = None
    if morphology_path:
        morph_path = Path(morphology_path)
    else:
        morph_candidate = resources_dir / f"{species_prefix}_morphology.csv"
        if morph_candidate.exists():
            morph_path = morph_candidate

    if veg_path is None or not veg_path.exists():
        raise FileNotFoundError(
            f"Unable to locate vegetation/texture CSV for species '{species}'. "
            f"Provide --csv-path or ensure {resources_dir} contains {species_prefix}_veg_texture_combined.csv"
        )

    if morph_path is None or not morph_path.exists():
        raise FileNotFoundError(
            f"Unable to locate morphology CSV for species '{species}'. "
            f"Provide --morphology-path or ensure {resources_dir} contains {species_prefix}_morphology.csv"
        )

    return veg_path.resolve(), morph_path.resolve(), species_prefix


def main():
    parser = argparse.ArgumentParser(description='Populate SQLite database with plant analysis data')
    parser.add_argument('--species', type=str,
                       help='Species name (e.g., Sorghum, Corn, Cotton). Defaults to Sorghum.')
    parser.add_argument('--csv-path', type=str,
                       help='Explicit path to the vegetation/texture features CSV file')
    parser.add_argument('--morphology-path', type=str,
                       help='Explicit path to the morphology features CSV file')
    parser.add_argument('--resources-dir', type=str, default=str(Path(project_root) / 'backend' / 'db' / 'resources'),
                       help='Directory containing species CSV resources (defaults to backend/db/resources)')
    
    args = parser.parse_args()
    input_species = (args.species or "Sorghum").strip()
    resources_dir = Path(args.resources_dir).resolve()

    if not resources_dir.exists():
        print(f"Error: Resources directory not found: {resources_dir}")
        sys.exit(1)

    try:
        veg_csv_path, morphology_csv_path, species_label = resolve_csv_paths(
            input_species,
            args.csv_path,
            args.morphology_path,
            resources_dir
        )
    except FileNotFoundError as exc:
        print(f"Error: {exc}")
        sys.exit(1)
    
    # Create database tables if they don't exist
    print("Creating database tables...")
    create_db_and_tables()
    
    # Load the combined features CSV
    print(f"Loading vegetation/texture data from: {veg_csv_path}")
    df = pd.read_csv(veg_csv_path)
    
    # Load morphology data if available
    morphology_df = None
    if morphology_csv_path:
        print(f"Loading morphology data from: {morphology_csv_path}")
        morphology_df = pd.read_csv(morphology_csv_path)
        print(f"Loaded morphology data: {len(morphology_df)} records")
    
    # Use the vegetation indices from models.py to match columns
    veg_cols = [col for col in df.columns if any(index in col for index in VEGETATION_INDICES)]
    tex_cols = [col for col in df.columns if any(index in col for index in TEXTURE_FEATURES) and 'CIgreen' not in col]
    
    print(f"Found {len(veg_cols)} vegetation columns and {len(tex_cols)} texture columns")
    
    # Prepare morphology lookup for quick joins
    morphology_lookup = {}
    if morphology_df is not None:
        morphology_lookup = {
            row['plant_id']: row
            for _, row in morphology_df.iterrows()
            if pd.notna(row.get('plant_id'))
        }

    # Open a DB session
    session = SessionLocal()
    added_plants = set()
    added_processed = 0
    added_veg_timeline = 0
    added_tex_timeline = 0
    added_morph_timeline = 0
    
    # Dictionary to track dates captured for each plant
    plant_dates = {}
    
    try:
        for idx, row in df.iterrows():
            try:
                raw_id = row['plant_id']
                plant_id, date_str, frame = parse_plant_id(raw_id)
                date_captured = datetime.strptime(date_str, "%Y-%m-%d").date()
                
                # Track dates for each plant
                full_plant_id = f"{species_label}_{plant_id}"
                if full_plant_id not in plant_dates:
                    plant_dates[full_plant_id] = set()
                plant_dates[full_plant_id].add(date_captured)
                
                # Insert Plant if not exists
                if plant_id not in added_plants:
                    plant = session.query(Plant).filter_by(id=full_plant_id).first()
                    if not plant:
                        plant = Plant(id=full_plant_id, name=None, species=species_label)
                        session.add(plant)
                        session.commit()
                    added_plants.add(plant_id)
                
                # Compose ProcessedData primary key
                processed_id = f"{species_label}_{plant_id}_{date_str}"
                
                # Extract features by type
                veg_features = extract_vegetation_features(row, veg_cols)
                texture_features = extract_texture_features(row, tex_cols)
                
                # Extract morphology features if available
                morphology_features = None
                if morphology_lookup:
                    morph_row = morphology_lookup.get(raw_id)
                    if morph_row is not None:
                        morphology_features = extract_morphology_features(morph_row)
                
                # Insert ProcessedData with JSON features
                processed = ProcessedData(
                    id=processed_id,
                    name=None,
                    plant_id=f"{species_label}_{plant_id}",
                    image_key=f"{S3_BASE_URL}/results/{species_label}_results/timeline_images/{plant_id}/{date_str}",
                    date_captured=date_captured,
                    vegetation_features=veg_features,
                    morphology_features=morphology_features,
                    texture_features=texture_features if texture_features else None
                )
                session.merge(processed)
                
                # Populate VegetationIndexTimeline for each vegetation index
                for index_name, stats in veg_features.items():
                    if all(stat in stats for stat in ['mean', 'median', 'std', 'q25', 'q75', 'min', 'max']):
                        veg_timeline = VegetationIndexTimeline(
                            plant_id=f"{species_label}_{plant_id}",
                            date_captured=date_captured,
                            index_type=index_name,
                            mean=float(stats['mean']),
                            median=float(stats['median']),
                            std=float(stats['std']),
                            q25=float(stats['q25']),
                            q75=float(stats['q75']),
                            min=float(stats['min']),
                            max=float(stats['max']),
                            index_image_key=f"{S3_BASE_URL}/results/{species_label}_results/timeline_images/{plant_id}/{date_str}/vegetation_indices/{index_name}.png"
                        )
                        session.merge(veg_timeline)
                        added_veg_timeline += 1
                    else:
                        print(f"Warning: Missing required stats for {index_name} in row {idx}")

                # Populate TextureTimeline for each texture feature
                for band_name, texture_types in texture_features.items():
                    for texture_type, stats in texture_types.items():
                        if all(stat in stats for stat in ['mean', 'median', 'std', 'q25', 'q75', 'min', 'max']):
                            texture_timeline = TextureTimeline(
                                plant_id=f"{species_label}_{plant_id}",
                                date_captured=date_captured,
                                band_name=band_name,
                                texture_type=texture_type,
                                mean=float(stats['mean']),
                                median=float(stats['median']),
                                std=float(stats['std']),
                                q25=float(stats['q25']),
                                q75=float(stats['q75']),
                                min=float(stats['min']),
                                max=float(stats['max']),
                                texture_image_key=f"{S3_BASE_URL}/results/{species_label}_results/timeline_images/{plant_id}/{date_str}/texture/{band_name}/{texture_type}.png"
                            )
                            session.merge(texture_timeline)
                            added_tex_timeline += 1
                        else:
                            print(f"Warning: Missing required stats for {band_name}_{texture_type} in row {idx}")
                
                # Populate MorphologyTimeline with partial data allowed; default missing values
                if morphology_features:
                    def get_num(key, default=0.0):
                        try:
                            return float(morphology_features.get(key, default))
                        except Exception:
                            return float(default)

                    def get_int(key, default=0):
                        try:
                            return int(morphology_features.get(key, default))
                        except Exception:
                            return int(default)

                    def get_obj(key, default):
                        return morphology_features.get(key, default)

                    morph_timeline = MorphologyTimeline(
                        plant_id=f"{species_label}_{plant_id}",
                        date_captured=date_captured,
                        size_area=get_num('size_area'),
                        size_convex_hull_area=get_num('size_convex_hull_area'),
                        size_solidity=get_num('size_solidity'),
                        size_perimeter=get_num('size_perimeter'),
                        size_width=get_num('size_width'),
                        size_height=get_num('size_height'),
                        size_longest_path=get_num('size_longest_path'),
                        size_center_of_mass=get_obj('size_center_of_mass', {"x": 0.0, "y": 0.0}),
                        size_convex_hull_vertices=get_obj('size_convex_hull_vertices', []),
                        size_ellipse_center=get_obj('size_ellipse_center', {"x": 0.0, "y": 0.0}),
                        size_ellipse_major_axis=get_num('size_ellipse_major_axis'),
                        size_ellipse_minor_axis=get_num('size_ellipse_minor_axis'),
                        size_ellipse_angle=get_num('size_ellipse_angle'),
                        size_ellipse_eccentricity=get_num('size_ellipse_eccentricity'),
                        size_num_leaves=get_int('size_num_leaves'),
                        size_num_branches=get_int('size_num_branches'),
                        morph_branch_pts=get_obj('morph_branch_pts', []),
                        morph_tips=get_obj('morph_tips', []),
                        morph_segment_path_length=get_obj('morph_segment_path_length', []),
                        morph_segment_eu_length=get_obj('morph_segment_eu_length', []),
                        morph_segment_curvature=get_obj('morph_segment_curvature', []),
                        morph_segment_angle=get_obj('morph_segment_angle', []),
                        morph_segment_tangent_angle=get_obj('morph_segment_tangent_angle', []),
                        morph_segment_insertion_angle=get_obj('morph_segment_insertion_angle', []),
                        morphology_image_key=f"{S3_BASE_URL}/results/{species_label}_results/timeline_images/{plant_id}/{date_str}/morphology/images/"
                    )
                    session.merge(morph_timeline)
                    added_morph_timeline += 1
                
                session.commit()
                added_processed += 1
                
                if idx < 5:  # Print first 5 for debugging
                    print(f"Row {idx}: Processed {processed_id}")
                    print(f"  Vegetation indices: {list(veg_features.keys())}")
                    print(f"  Texture features: {len(texture_features)} bands")
                    print(f"  Morphology features: {'Yes' if morphology_features else 'No'}")
                    
            except Exception as e:
                print(f"Error processing row {idx}: {e}")
                session.rollback()

        # Update plants with their captured dates
        print("\nUpdating plants with captured dates...")
        for plant_id, dates in plant_dates.items():
            try:
                plant = session.query(Plant).filter_by(id=plant_id).first()
                if plant:
                    # Convert set of dates to sorted list of date strings
                    dates_list = sorted([date.isoformat() for date in dates])
                    plant.dates_captured = dates_list
                    session.commit()
                    print(f"Updated {plant_id} with {len(dates)} captured dates")
            except Exception as e:
                print(f"Error updating dates for {plant_id}: {e}")
                session.rollback()

    except Exception as e:
        print(f"Error during database population: {e}")
        session.rollback()
    finally:
        session.close()
    
    print(f"\nDatabase population complete!")
    print(f"  Plants added/updated: {len(added_plants)}")
    print(f"  Plants with captured dates: {len(plant_dates)}")
    print(f"  ProcessedData records: {added_processed}")
    print(f"  VegetationIndexTimeline entries: {added_veg_timeline}")
    print(f"  TextureTimeline entries: {added_tex_timeline}")
    print(f"  MorphologyTimeline entries: {added_morph_timeline}")
    print(f"  Database location: sqlite:////home/nazaro/Desktop/Github_repo/Plant_Analysis_tool/local_plant_dev.db")

if __name__ == "__main__":
    main()

