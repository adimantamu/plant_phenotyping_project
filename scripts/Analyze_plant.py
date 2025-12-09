#!/usr/bin/env python3
"""
Plant Analysis Pipeline Script

This script processes plant images from S3 to run the analysis pipeline
for all plants and dates in a specified dataset. It automatically selects
the middle frame from available TIF files for each plant.

The script structure follows:
- Dataset: {crop}_dataset (e.g., Corn_dataset, Cotton_dataset)
- Date folders: YYYY-MM-DD format
- Plant folders: plant identifiers
- TIF files: frame images (selects middle frame)

Usage:
    # Process all plants and dates for a dataset
    python3 Analyze_plant.py --dataset Corn_dataset
    
    # Force reprocessing to backfill database entries
    python3 Analyze_plant.py --dataset Cotton_dataset --populate-db
    
    # Process specific plant across all dates
    python3 Analyze_plant.py --dataset Cotton_dataset --plant plant1 --all-dates
    
    # Process specific plant-date combination
    python3 Analyze_plant.py --dataset Corn_dataset --plant plant2 --date 2024-01-15
    
    # Show help
    python3 Analyze_plant.py --help
"""

import os
import sys
import logging
import re
from datetime import datetime, date
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from collections import defaultdict

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    # Try to load from the correct .env file location
    env_file = Path(__file__).parent.parent / 'docker' / 'common' / '.env'
    if env_file.exists():
        load_dotenv(env_file)
    else:
        # Fallback to default dotenv behavior
        load_dotenv()
except ImportError:
    # If python-dotenv is not available, try to load manually
    env_file = Path(__file__).parent.parent / 'docker' / 'common' / '.env'
    if env_file.exists():
        with open(env_file, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    os.environ[key.strip()] = value.strip()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('plant_analysis.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

class PlantAnalyzer:
    """Main class for running plant analysis pipeline on S3 data."""
    
    def __init__(self, output_base_path: str = "results", populate_db_mode: bool = False):
        """
        Initialize the analyzer.
        
        Args:
            output_base_path: Base path for output images
            populate_db_mode: When True, always process plant-date combinations to
                backfill the database even if outputs already exist in S3
        """
        # Get S3 bucket from environment variables
        self.s3_bucket = os.getenv('S3_BUCKET_NAME')
        if not self.s3_bucket:
            logger.error("S3_BUCKET_NAME environment variable not set")
            logger.error("Please check your .env file or set the environment variable")
            logger.error("Expected format: S3_BUCKET_NAME=your-bucket-name")
            sys.exit(1)
            
        self.output_base_path = Path(output_base_path)
        self.populate_db_mode = populate_db_mode
        self.s3_client = None
        self._init_s3_client()
        
        # Track processed date strings (ISO format) for each plant
        self.processed_dates = defaultdict(set)  # plant_id -> set[str]
        
        # Initialize database connection
        self.db_session = None
        self._init_database()
        
    def _init_database(self):
        """Initialize database connection."""
        try:
            # Ensure project root is on sys.path so 'backend' package is importable
            project_root = Path(__file__).resolve().parents[1]
            project_root_str = str(project_root)
            if project_root_str not in sys.path:
                sys.path.insert(0, project_root_str)

            # Import using absolute package paths
            from backend.db.database import SessionLocal, engine
            from backend.db.models import Plant, Base
            from backend.services.db_service import PlantService
            
            # Create all tables if they don't exist
            Base.metadata.create_all(bind=engine)
            logger.info(f"Database engine URL: {engine.url}")
            logger.info("Database tables created/verified")
            
            self.db_session = SessionLocal()
            self.Plant = Plant
            self.PlantService = PlantService
            logger.info("Successfully connected to database")
            
        except Exception as e:
            logger.error(f"Error connecting to database: {e}")
            logger.error("Database updates will be skipped")
            self.db_session = None
        
    def _serialize_date_value(self, value) -> str:
        """Convert supported date-like objects to ISO strings for JSON storage."""
        if isinstance(value, datetime):
            value = value.date()
        if isinstance(value, date):
            return value.isoformat()
        return str(value)

    def _merge_date_collections(self, existing_dates, new_dates) -> List[str]:
        """Merge date collections ensuring ISO string format and uniqueness."""
        merged = set()
        for collection in (existing_dates or [], new_dates or []):
            for item in collection:
                try:
                    merged.add(self._serialize_date_value(item))
                except Exception as exc:
                    logger.warning(f"Unable to serialize date value {item}: {exc}")
        return sorted(merged)

    def _init_s3_client(self):
        """Initialize S3 client with error handling."""
        try:
            import boto3
            from botocore.exceptions import ClientError, NoCredentialsError
            
            self.s3_client = boto3.client('s3')
            # Test connection
            self.s3_client.head_bucket(Bucket=self.s3_bucket)
            logger.info(f"Successfully connected to S3 bucket: {self.s3_bucket}")
        except ImportError:
            logger.error("boto3 not available. Please install with: pip install boto3")
            sys.exit(1)
        except NoCredentialsError:
            logger.error("AWS credentials not found. Please configure AWS credentials.")
            sys.exit(1)
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == 'NoSuchBucket':
                logger.error(f"S3 bucket '{self.s3_bucket}' does not exist.")
                sys.exit(1)
            else:
                logger.error(f"Error accessing S3 bucket: {e}")
                sys.exit(1)
    
    def list_datasets(self) -> List[str]:
        """List all available datasets in the S3 bucket."""
        try:
            response = self.s3_client.list_objects_v2(
                Bucket=self.s3_bucket,
                Delimiter='/'
            )
            
            datasets = []
            for prefix in response.get('CommonPrefixes', []):
                prefix_name = prefix['Prefix'].rstrip('/')
                if prefix_name.endswith('_dataset'):
                    datasets.append(prefix_name)
            
            logger.info(f"Found datasets: {datasets}")
            return datasets
            
        except Exception as e:
            logger.error(f"Error listing datasets: {e}")
            return []
    
    def list_dates_for_dataset(self, dataset: str) -> List[str]:
        """List all dates available for a dataset."""
        try:
            prefix = f"{dataset}/"
            response = self.s3_client.list_objects_v2(
                Bucket=self.s3_bucket,
                Prefix=prefix,
                Delimiter='/'
            )
            
            dates = []
            for prefix_obj in response.get('CommonPrefixes', []):
                # Extract date from path like "Corn_dataset/2024-01-15/"
                date_str = prefix_obj['Prefix'].split('/')[-2]
                if self._is_valid_date(date_str):
                    dates.append(date_str)
            
            dates.sort()  # Sort dates chronologically
            logger.info(f"Found {len(dates)} dates for {dataset}: {dates}")
            return dates
            
        except Exception as e:
            logger.error(f"Error listing dates for {dataset}: {e}")
            return []
    
    def list_plants_for_date(self, dataset: str, date_str: str) -> List[str]:
        """List all plants available for a specific date."""
        try:
            prefix = f"{dataset}/{date_str}/"
            response = self.s3_client.list_objects_v2(
                Bucket=self.s3_bucket,
                Prefix=prefix,
                Delimiter='/'
            )
            
            plants = []
            for prefix_obj in response.get('CommonPrefixes', []):
                plant_name = prefix_obj['Prefix'].split('/')[-2]
                plants.append(plant_name)
            
            logger.info(f"Found {len(plants)} plants for {dataset} on {date_str}: {plants}")
            return plants
            
        except Exception as e:
            logger.error(f"Error listing plants for {dataset} on {date_str}: {e}")
            return []
    
    def _is_valid_date(self, date_str: str) -> bool:
        """Check if a string represents a valid date format."""
        try:
            datetime.strptime(date_str, '%Y-%m-%d')
            return True
        except ValueError:
            return False
    
    def find_tif_files_for_plant(self, dataset: str, date_str: str, plant_name: str) -> List[str]:
        """
        Find all TIF files for a plant and return them sorted by frame number.
        
        Returns:
            List of S3 keys for TIF files sorted by frame number
        """
        base_prefix = f"{dataset}/{date_str}/{plant_name}/"
        
        try:
            # List objects in plant folder
            response = self.s3_client.list_objects_v2(
                Bucket=self.s3_bucket,
                Prefix=base_prefix
            )
            
            tif_files = []
            for obj in response.get('Contents', []):
                key = obj['Key']
                if key.lower().endswith('.tif') or key.lower().endswith('.tiff'):
                    tif_files.append(key)
            
            # Sort by frame number if present in filename
            def extract_frame_number(key):
                # Look for patterns like "plant1_frame1.tif", "plant1_1.tif", etc.
                filename = os.path.basename(key)
                # Try to extract frame number from various patterns
                patterns = [
                    r'Image_(\d+)\.(tif|tiff)$',  # Image_1.tif
                    r'_frame(\d+)\.(tif|tiff)$',  # _frame1.tif
                    r'_(\d+)\.(tif|tiff)$',       # _1.tif
                    r'(\d+)\.(tif|tiff)$',        # 1.tif
                ]
                
                for pattern in patterns:
                    match = re.search(pattern, filename, re.IGNORECASE)
                    if match:
                        return int(match.group(1))
                
                # If no frame number found, use filename for sorting
                return 0
            
            tif_files.sort(key=extract_frame_number)
            logger.info(f"Found {len(tif_files)} TIF files for {plant_name} on {date_str}: {[os.path.basename(f) for f in tif_files]}")
            return tif_files
            
        except Exception as e:
            logger.error(f"Error finding TIF files for {plant_name} on {date_str}: {e}")
            return []
    
    def select_middle_frame(self, tif_files: List[str]) -> Optional[str]:
        """
        Select the middle frame from a list of TIF files.
        
        Args:
            tif_files: List of S3 keys for TIF files (should be sorted by frame number)
            
        Returns:
            S3 key for the middle frame or None if no files
        """
        if not tif_files:
            return None
        
        # Calculate middle index
        middle_index = len(tif_files) // 2
        
        # For even number of files, we'll take the "upper middle" (e.g., frame 6 out of 10)
        # For odd number of files, we'll take the true middle (e.g., frame 2 out of 3)
        if len(tif_files) % 2 == 0:
            middle_index = len(tif_files) // 2  # This gives us the "upper middle"
        else:
            middle_index = len(tif_files) // 2  # This gives us the true middle
        
        selected_file = tif_files[middle_index]
        logger.info(f"Selected middle frame: {os.path.basename(selected_file)} (frame {middle_index + 1} of {len(tif_files)})")
        return selected_file
    
    def check_plant_date_processed(self, dataset: str, plant_name: str, date_str: str) -> bool:
        """
        Check if a plant-date combination has already been processed by looking for existing files.
        
        Returns:
            True if already processed, False otherwise
        """
        try:
            # Extract crop name from dataset (e.g., "Corn_dataset" -> "Corn")
            crop_name = dataset.replace('_dataset', '')
            
            # Check for key files that indicate processing is complete
            prefix = f"results/{crop_name}_results/timeline_images/{plant_name}/{date_str}/"
            key_files = ["original.png", "mask.png"]
            
            for file_name in key_files:
                s3_key = f"{prefix}{file_name}"
                try:
                    self.s3_client.head_object(Bucket=self.s3_bucket, Key=s3_key)
                    logger.info(f"Found existing file {s3_key} - {plant_name} on {date_str} already processed")
                    return True
                except Exception:
                    # File doesn't exist, continue checking
                    continue
            
            return False
            
        except Exception as e:
            logger.warning(f"Error checking if {plant_name} on {date_str} is already processed: {e}")
            return False

    def process_plant_date(self, dataset: str, plant_name: str, date_str: str) -> bool:
        """
        Process a single plant-date combination using pipeline_runner.
        """
        try:
            already_processed = self.check_plant_date_processed(dataset, plant_name, date_str)
            if already_processed and not self.populate_db_mode:
                logger.info(f"Skipping {plant_name} on {date_str} - already processed")
                print(f"Skipping {plant_name} on {date_str} - already processed")
                return True  # Return True since it's "successfully" skipped
            if already_processed and self.populate_db_mode:
                logger.info(
                    f"Populate DB mode enabled - reprocessing {plant_name} on {date_str} "
                    "to backfill database entries"
                )
            logger.info(f"Processing {plant_name} on {date_str}")
            
            # Find all TIF files for this plant
            tif_files = self.find_tif_files_for_plant(dataset, date_str, plant_name)
            
            if not tif_files:
                logger.warning(f"No TIF files found for {plant_name} on {date_str}")
                return False
            
            # Select middle frame
            middle_frame_key = self.select_middle_frame(tif_files)
            
            if middle_frame_key is None:
                logger.warning(f"Could not select middle frame for {plant_name} on {date_str}")
                return False
            
            # Import and use pipeline_runner via absolute package path
            project_root = Path(__file__).resolve().parents[1]
            project_root_str = str(project_root)
            if project_root_str not in sys.path:
                sys.path.insert(0, project_root_str)
            from backend.services.pipeline_runner import process_plant_image
            from backend.services.db_service import ProcessedDataService, VegetationIndexService, TextureService, MorphologyService
            from backend.db.models import VegetationIndexTimeline, TextureTimeline, MorphologyTimeline
            
            # Process using pipeline_runner
            logger.info(f"Running pipeline for {plant_name} on {date_str} using {os.path.basename(middle_frame_key)}")
            result = process_plant_image(self.s3_bucket, middle_frame_key)

            if result is None:
                logger.warning(f"Pipeline failed for {plant_name} on {date_str}")
                return False

            # Track the processed date for this plant
            crop_name = dataset.replace('_dataset', '')
            plant_id = f"{crop_name}_{plant_name}"
            capture_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            capture_date_serialized = self._serialize_date_value(capture_date)
            self.processed_dates[plant_id].add(capture_date_serialized)
            logger.info(f"Tracked processed date {capture_date_serialized} for plant {plant_id}")

            # Persist processed data and features to the database
            try:
                if self.db_session:
                    vegetation_features = result.get('vegetation_features')
                    texture_features = result.get('texture_features')
                    morphology_all = result.get('morphology', {})
                    morphology_features = morphology_all

                    # Use a fresh database session for each service call
                    from backend.db.database import SessionLocal
                    service_db = SessionLocal()
                    try:
                        ProcessedDataService.create_processed_data_entry(
                            db=service_db,
                            plant_id=plant_id,
                            date_captured=capture_date,
                            image_key=middle_frame_key,
                            vegetation_features=vegetation_features,
                            morphology_features=morphology_features,
                            texture_features=texture_features
                        )
                    finally:
                        service_db.close()
                    logger.info(f"Saved processed data to DB for {plant_id} on {date_str}")

                    # Create or update Plant record immediately
                    self._create_or_update_plant_record(plant_id, crop_name, capture_date)

                    # Populate VegetationIndexTimeline
                    if vegetation_features:
                        for veg_entry in vegetation_features:
                            if isinstance(veg_entry, dict) and 'index' in veg_entry:
                                index_name = veg_entry['index']
                                stats = veg_entry
                                if all(stat in stats for stat in ['mean', 'median', 'std', 'q25', 'q75', 'min', 'max']):
                                    try:
                                        veg_db = SessionLocal()
                                        try:
                                            VegetationIndexService.create_vegetation_index_entry(
                                                db=veg_db,
                                                plant_id=plant_id,
                                                date_captured=capture_date,
                                                index_type=index_name,
                                                mean=float(stats['mean']),
                                                median=float(stats['median']),
                                                std=float(stats['std']),
                                                q25=float(stats['q25']),
                                                q75=float(stats['q75']),
                                                min_val=float(stats['min']),
                                                max_val=float(stats['max']),
                                                index_image_key=f"results/{crop_name}_results/timeline_images/{plant_name}/{date_str}/vegetation_indices/{index_name}.png"
                                            )
                                        finally:
                                            veg_db.close()
                                    except Exception as e:
                                        logger.warning(f"Failed to save vegetation index {index_name} for {plant_id}: {e}")

                    # Populate TextureTimeline - collect all stats per band/texture combo
                    if texture_features:
                        texture_stats = {}
                        for tex_entry in texture_features:
                            if isinstance(tex_entry, dict) and 'plant_id' in tex_entry:
                                for key, value in tex_entry.items():
                                    if key != 'plant_id' and isinstance(value, (int, float)):
                                        parts = key.split('_')
                                        if len(parts) >= 3:
                                            texture_types = ['orig', 'lbp', 'hog', 'lac1', 'lac2', 'lac3']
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
                                                band_name = '_'.join(band_parts)
                                                stat_suffix = '_'.join(remaining_parts)
                                                stat_identifiers = ['mean', 'std', 'max', 'min', 'median', 'q25', 'q75', 'nan_fraction']
                                                
                                                if stat_suffix in stat_identifiers:
                                                    combo_key = f"{band_name}_{texture_type}"
                                                    if combo_key not in texture_stats:
                                                        texture_stats[combo_key] = {'band': band_name, 'texture': texture_type, 'stats': {}}
                                                    texture_stats[combo_key]['stats'][stat_suffix] = value

                        # Save texture timeline entries for complete stat sets
                        for combo_key, data in texture_stats.items():
                            stats = data['stats']
                            if all(stat in stats for stat in ['mean', 'median', 'std', 'q25', 'q75', 'min', 'max']):
                                try:
                                    tex_db = SessionLocal()
                                    try:
                                        TextureService.create_texture_entry(
                                            db=tex_db,
                                            plant_id=plant_id,
                                            date_captured=capture_date,
                                            band_name=data['band'],
                                            texture_type=data['texture'],
                                            mean=float(stats['mean']),
                                            median=float(stats['median']),
                                            std=float(stats['std']),
                                            q25=float(stats['q25']),
                                            q75=float(stats['q75']),
                                            min_val=float(stats['min']),
                                            max_val=float(stats['max']),
                                            texture_image_key=f"results/{crop_name}_results/timeline_images/{plant_name}/{date_str}/texture/{data['band']}_{data['texture']}.png"
                                        )
                                    finally:
                                        tex_db.close()
                                except Exception as e:
                                    logger.warning(f"Failed to save texture {combo_key} for {plant_id}: {e}")

                    # Populate MorphologyTimeline
                    if morphology_features:
                        size_traits = morphology_features.get('size_traits', {})
                        morph_traits = morphology_features.get('morphology_traits', {})
                        
                        # Helper functions for safe value extraction
                        def get_num(key, default=0.0):
                            try:
                                return float(size_traits.get(key, default))
                            except Exception:
                                return float(default)

                        def get_int(key, default=0):
                            try:
                                return int(size_traits.get(key, default))
                            except Exception:
                                return int(default)

                        def get_obj(key, default):
                            return morph_traits.get(key, default)

                    try:
                        morph_db = SessionLocal()
                        try:
                            MorphologyService.create_morphology_entry(
                                db=morph_db,
                                plant_id=plant_id,
                                date_captured=capture_date,
                                size_area=get_num('area'),
                                size_convex_hull_area=get_num('convex_hull_area', 0.0),
                                size_solidity=get_num('solidity', 0.0),
                                size_perimeter=get_num('perimeter'),
                                size_width=get_num('width'),
                                size_height=get_num('height'),
                                size_longest_path=get_num('longest_path'),
                                size_center_of_mass=get_obj('center_of_mass', {"x": 0.0, "y": 0.0}),
                                size_convex_hull_vertices=get_obj('convex_hull_vertices', []),
                                size_ellipse_center=get_obj('ellipse_center', {"x": 0.0, "y": 0.0}),
                                size_ellipse_major_axis=get_num('ellipse_major_axis'),
                                size_ellipse_minor_axis=get_num('ellipse_minor_axis'),
                                size_ellipse_angle=get_num('ellipse_angle', 0.0),
                                size_ellipse_eccentricity=get_num('ellipse_eccentricity', 0.0),
                                size_num_leaves=get_int('num_leaves'),
                                size_num_branches=get_int('num_branches'),
                                morph_branch_pts=get_obj('branch_pts', []),
                                morph_tips=get_obj('tips', []),
                                morph_segment_path_length=get_obj('segment_path_length', []),
                                morph_segment_eu_length=get_obj('segment_eu_length', []),
                                morph_segment_curvature=get_obj('segment_curvature', []),
                                morph_segment_angle=get_obj('segment_angle', []),
                                morph_segment_tangent_angle=get_obj('segment_tangent_angle', []),
                                morph_segment_insertion_angle=get_obj('segment_insertion_angle', []),
                                morphology_image_key=f"results/{crop_name}_results/timeline_images/{plant_name}/{date_str}/morphology/images/"
                            )
                        finally:
                            morph_db.close()
                    except Exception as e:
                        logger.warning(f"Failed to save morphology for {plant_id}: {e}")
            except Exception as e:
                logger.warning(f"Failed to save processed features to DB for {plant_id} on {date_str}: {e}")

            return True
            
        except Exception as e:
            logger.error(f"Error processing {plant_name} on {date_str}: {e}")
            return False
    
    def process_dataset(self, dataset: str) -> Dict[str, int]:
        """
        Process all plants and dates for a dataset.
        """
        logger.info(f"Starting processing for dataset: {dataset}")
        
        # Get all dates
        all_dates = self.list_dates_for_dataset(dataset)
        
        if not all_dates:
            logger.warning(f"No dates found for dataset {dataset}")
            return {"total": 0, "success": 0, "failed": 0}
        
        total_plants = 0
        successful_plants = 0
        failed_plants = 0
        
        # Process each date
        for date_str in all_dates:
            logger.info(f"Processing date: {date_str}")
            
            # Get plants for this date
            plants = self.list_plants_for_date(dataset, date_str)
            
            if not plants:
                logger.warning(f"No plants found for {dataset} on {date_str}")
                continue
            
            # Process each plant
            for plant_name in plants:
                total_plants += 1
                
                if self.process_plant_date(dataset, plant_name, date_str):
                    successful_plants += 1
                else:
                    failed_plants += 1
                
                # Progress update
                if total_plants % 10 == 0:
                    logger.info(f"Progress: {total_plants} plants processed, "
                              f"{successful_plants} successful, {failed_plants} failed")
        
        # Final statistics
        stats = {
            "total": total_plants,
            "success": successful_plants,
            "failed": failed_plants
        }
        
        logger.info(f"Completed processing for {dataset}. "
                   f"Total: {total_plants}, Success: {successful_plants}, Failed: {failed_plants}")
        
        return stats
    
    def process_plant_all_dates(self, dataset: str, plant_name: str) -> Dict[str, int]:
        """
        Process all dates for a specific plant.
        
        Args:
            dataset: Dataset name (e.g., 'Corn_dataset')
            plant_name: Plant name (e.g., 'plant1')
            
        Returns:
            Dictionary with processing statistics
        """
        logger.info(f"Processing all dates for {dataset} - {plant_name}")
        
        # Get all dates for this dataset
        dates = self.list_dates_for_dataset(dataset)
        
        if not dates:
            logger.warning(f"No dates found for {dataset}")
            return {"total": 0, "success": 0, "failed": 0}
        
        total_dates = len(dates)
        successful_dates = 0
        failed_dates = 0
        
        logger.info(f"Found {total_dates} dates for {dataset} - {plant_name}: {dates}")
        
        # Process each date for this plant
        for date_str in dates:
            logger.info(f"Processing {dataset} - {plant_name} on {date_str}")
            
            if self.process_plant_date(dataset, plant_name, date_str):
                successful_dates += 1
                logger.info(f"✓ Successfully processed {dataset} - {plant_name} on {date_str}")
            else:
                failed_dates += 1
                logger.warning(f"✗ Failed to process {dataset} - {plant_name} on {date_str}")
        
        # Final statistics
        stats = {
            "total": total_dates,
            "success": successful_dates,
            "failed": failed_dates
        }
        
        logger.info(f"Completed processing all dates for {dataset} - {plant_name}. "
                   f"Total: {total_dates}, Success: {successful_dates}, Failed: {failed_dates}")
        
        # Update plant dates in database
        logger.info(f"\n{'='*50}")
        logger.info("UPDATING PLANT DATES IN DATABASE")
        logger.info(f"{'='*50}")
        self.update_plant_dates_in_database()
        
        return stats
    
    def _create_or_update_plant_record(self, plant_id: str, species: str, capture_date):
        """Create or update Plant record immediately after processing."""
        if not self.db_session:
            logger.warning("Database connection not available, skipping plant record creation")
            return
        
        try:
            # Check if plant already exists
            existing_plant = self.db_session.query(self.Plant).filter(self.Plant.id == plant_id).first()
            capture_date_display = self._serialize_date_value(capture_date)
            if existing_plant:
                merged_dates = self._merge_date_collections(existing_plant.dates_captured, [capture_date])
                existing_plant.dates_captured = merged_dates
                logger.info(f"Updated existing plant {plant_id} with date {capture_date_display}")
            else:
                # Create new plant
                initial_dates = self._merge_date_collections([], [capture_date])
                plant = self.Plant(
                    id=plant_id,
                    species=species,
                    dates_captured=initial_dates
                )
                self.db_session.merge(plant)
                logger.info(f"Created new plant {plant_id} for species {species} with date {capture_date_display}")
            
            # Commit immediately
            self.db_session.commit()
            
        except Exception as e:
            logger.error(f"Error creating/updating plant record for {plant_id}: {e}")
            self.db_session.rollback()

    def update_plant_dates_in_database(self):
        """Update the plant.dates_captured field in the database with processed dates."""
        if not self.db_session:
            logger.warning("Database connection not available, skipping date updates")
            return
        
        try:
            updated_plants = 0
            for plant_id, dates in self.processed_dates.items():
                if dates:  # Only update if we have dates
                    incoming_dates = self._merge_date_collections([], dates)
                    # Get or create plant
                    plant = self.db_session.query(self.Plant).filter(self.Plant.id == plant_id).first()
                    
                    if plant:
                        existing_dates = self._merge_date_collections([], plant.dates_captured)
                        existing_set = set(existing_dates)
                        incoming_set = set(incoming_dates)
                        new_dates = sorted(incoming_set - existing_set)
                        combined_dates = sorted(existing_set.union(incoming_set))
                        plant.dates_captured = combined_dates
                        logger.info(
                            f"Updated plant {plant_id}: added {len(new_dates)} new dates (total {len(combined_dates)})"
                        )
                    else:
                        # Create new plant (extract species from plant_id)
                        species = plant_id.split('_')[0] if '_' in plant_id else 'Unknown'
                        plant = self.Plant(
                            id=plant_id,
                            species=species,
                            dates_captured=incoming_dates
                        )
                        self.db_session.merge(plant)
                        logger.info(f"Created new plant {plant_id} for species {species} with {len(incoming_dates)} dates")
                    
                    updated_plants += 1
            
            # Commit all changes
            self.db_session.commit()
            logger.info(f"Successfully updated {updated_plants} plants in database")
            
        except Exception as e:
            logger.error(f"Error updating plant dates in database: {e}")
            self.db_session.rollback()
            raise
    
    def cleanup(self):
        """Clean up database connection."""
        if self.db_session:
            self.db_session.close()
            logger.info("Database connection closed")
    
    def run(self, dataset: str) -> Dict[str, int]:
        """
        Main execution method. Processes all plants and dates for a dataset.
        """
        logger.info(f"Starting plant analysis process for dataset: {dataset}")
        if self.populate_db_mode:
            logger.info("Populate DB mode active: skipping S3 result shortcut to ensure database entries are created/updated")
        
        # Verify dataset exists
        available_datasets = self.list_datasets()
        if dataset not in available_datasets:
            logger.error(f"Dataset '{dataset}' not found. Available datasets: {available_datasets}")
            return {"total": 0, "success": 0, "failed": 0}
        
        # Process the dataset
        stats = self.process_dataset(dataset)
        
        # Update plant dates in database
        logger.info(f"\n{'='*50}")
        logger.info("UPDATING PLANT DATES IN DATABASE")
        logger.info(f"{'='*50}")
        self.update_plant_dates_in_database()
        
        return stats


def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Run plant analysis pipeline on S3 TIF files')
    parser.add_argument('--dataset', type=str, required=True, 
                       help='Dataset name (e.g., Corn_dataset, Cotton_dataset)')
    parser.add_argument('--plant', type=str, 
                       help='Plant name (e.g., plant1) - if specified, process only this plant')
    parser.add_argument('--date', type=str, 
                       help='Date in YYYY-MM-DD format - if specified with --plant, process only this date')
    parser.add_argument('--all-dates', action='store_true', 
                       help='Process all dates for the specified plant (requires --plant)')
    parser.add_argument('--populate-db', action='store_true',
                       help='Reprocess plant images even if outputs exist to ensure database is fully populated')
    
    args = parser.parse_args()
    
    # Validate arguments
    if args.plant and not args.all_dates and not args.date:
        logger.error("When specifying --plant, you must also specify either --all-dates or --date")
        sys.exit(1)
    
    if args.all_dates and not args.plant:
        logger.error("--all-dates requires --plant argument")
        sys.exit(1)
    
    analyzer = None
    try:
        # Create analyzer
        analyzer = PlantAnalyzer(populate_db_mode=args.populate_db)
        
        # Check if processing specific plant
        if args.plant:
            if args.date:
                # Process specific plant-date combination
                logger.info(f"Processing {args.dataset} - {args.plant} on {args.date}")
                success = analyzer.process_plant_date(args.dataset, args.plant, args.date)
                if success:
                    logger.info("Processing completed successfully!")
                    sys.exit(0)
                else:
                    logger.error("Processing failed!")
                    sys.exit(1)
            else:
                # Process all dates for specific plant
                logger.info(f"Processing all dates for {args.dataset} - {args.plant}")
                stats = analyzer.process_plant_all_dates(args.dataset, args.plant)
                
                # Exit with error code if any failures
                if stats['failed'] > 0:
                    logger.warning(f"Completed with {stats['failed']} failures")
                    sys.exit(1)
                else:
                    logger.info("All processing completed successfully!")
                    sys.exit(0)
        else:
            # Process entire dataset
            stats = analyzer.run(args.dataset)
            
            # Exit with error code if any failures
            if stats['failed'] > 0:
                logger.warning(f"Completed with {stats['failed']} failures")
                sys.exit(1)
            else:
                logger.info("All processing completed successfully!")
                sys.exit(0)
            
    except KeyboardInterrupt:
        logger.info("Processing interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        sys.exit(1)
    finally:
        # Ensure cleanup is called
        if analyzer:
            analyzer.cleanup()


if __name__ == "__main__":
    main()
