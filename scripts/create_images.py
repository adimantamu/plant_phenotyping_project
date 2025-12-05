#!/usr/bin/env python3
"""
Morphological Image Generation Script

This script processes plant images from S3 to generate morphological analysis images
for all plants and dates. It uses the existing pipeline_runner.py logic and saves all
output images to AWS S3.

The script automatically skips processing plants that already have processed files
for a given date, checking for the existence of key output files (original.png, mask.png).

Usage:
    # Process all species and plants (default behavior)
    python3 create_images.py
    
    # Process all dates for a specific plant
    python3 create_images.py --species Sorghum --plant plant1 --all-dates
    
    # Show help
    python3 create_images.py --help
"""

import os
import sys
import logging
from datetime import datetime, date
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from collections import defaultdict

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    # Try multiple .env file locations
    env_files = [
        Path(__file__).parent.parent / '.env',
        Path(__file__).parent.parent / '.env.local',
        Path(__file__).parent.parent / 'docker' / 'common' / '.env'
    ]
    
    loaded = False
    for env_file in env_files:
        if env_file.exists():
            load_dotenv(env_file, override=False)  # Don't override existing env vars
            loaded = True
            print(f"Loaded environment variables from {env_file}")
    
    if not loaded:
        # Fallback to default dotenv behavior
        load_dotenv(override=False)
        
except ImportError:
    # If python-dotenv is not available, try to load manually
    env_files = [
        Path(__file__).parent.parent / '.env',
        Path(__file__).parent.parent / '.env.local',
        Path(__file__).parent.parent / 'docker' / 'common' / '.env'
    ]
    
    for env_file in env_files:
        if env_file.exists():
            with open(env_file, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#') and '=' in line:
                        key, value = line.split('=', 1)
                        # Don't override existing environment variables
                        if key.strip() not in os.environ:
                            os.environ[key.strip()] = value.strip()
            break

# Configure logging
# logging.basicConfig(
#     level=logging.INFO,
#     format='%(asctime)s - %(levelname)s - %(message)s',
#     handlers=[
#         logging.FileHandler('morphology_generation.log'),
#         logging.StreamHandler(sys.stdout)
#     ]
#)
logger = logging.getLogger(__name__)

class ImageGenerator:
    """Main class for generating morphological images from S3 plant data."""
    
    def __init__(self, output_base_path: str = "results"):
        """
        Initialize the generator.
        
        Args:
            output_base_path: Base path for output images
        """
        # Get S3 bucket from environment variables
        self.s3_bucket = os.getenv('S3_BUCKET_NAME')
        if not self.s3_bucket:
            logger.error("S3_BUCKET_NAME environment variable not set")
            logger.error("Please check your .env file or set the environment variable")
            logger.error("Expected format: S3_BUCKET_NAME=your-bucket-name")
            sys.exit(1)
            
        self.output_base_path = Path(output_base_path)
        self.s3_client = None
        self._init_s3_client()
        
        # Track processed dates for each plant
        self.processed_dates = defaultdict(set)  # plant_id -> set of dates
        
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
            from backend.db.database import SessionLocal
            from backend.db.models import Plant
            from backend.services.db_service import PlantService
            
            self.db_session = SessionLocal()
            self.Plant = Plant
            self.PlantService = PlantService
            logger.info("Successfully connected to database")
            
        except Exception as e:
            logger.error(f"Error connecting to database: {e}")
            logger.error("Database updates will be skipped")
            self.db_session = None
        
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
    
    def list_species_datasets(self) -> List[str]:
        """List all species datasets in the S3 bucket."""
        try:
            response = self.s3_client.list_objects_v2(
                Bucket=self.s3_bucket,
                Delimiter='/'
            )
            
            species_datasets = []
            for prefix in response.get('CommonPrefixes', []):
                prefix_name = prefix['Prefix'].rstrip('/')
                if prefix_name.endswith('_dataset'):
                    species = prefix_name.replace('_dataset', '')
                    species_datasets.append(species)
            
            logger.info(f"Found species datasets: {species_datasets}")
            return species_datasets
            
        except Exception as e:
            logger.error(f"Error listing species datasets: {e}")
            return []
    
    def list_dates_for_species(self, species: str) -> List[str]:
        """List all dates available for a species."""
        try:
            # Handle special case for Mullet (stored as "Dr. Mullet's Sorghum")
            if species.lower() == 'mullet':
                prefix = "Dr. Mullet's Sorghum/"
            else:
                prefix = f"{species}_dataset/"
            
            response = self.s3_client.list_objects_v2(
                Bucket=self.s3_bucket,
                Prefix=prefix,
                Delimiter='/'
            )
            
            dates = []
            for prefix_obj in response.get('CommonPrefixes', []):
                # print(prefix_obj)
                date_str = prefix_obj['Prefix'].split('/')[-2]  # Get date from path
                if self._is_valid_date(date_str):
                    dates.append(date_str)
            
            dates.sort()  # Sort dates chronologically
            logger.info(f"Found {len(dates)} dates for {species}: {dates}")
            return dates
            
        except Exception as e:
            logger.error(f"Error listing dates for {species}: {e}")
            return []
    
    def list_plants_for_date(self, species: str, date_str: str) -> List[str]:
        """List all plants available for a specific date."""
        try:
            # Handle special case for Mullet (stored as "Dr. Mullet's Sorghum")
            if species.lower() == 'mullet':
                prefix = f"Dr. Mullet's Sorghum/{date_str}/"
            else:
                prefix = f"{species}_dataset/{date_str}/"
            
            response = self.s3_client.list_objects_v2(
                Bucket=self.s3_bucket,
                Prefix=prefix,
                Delimiter='/'
            )
            
            plants = []
            for prefix_obj in response.get('CommonPrefixes', []):
                plant_name = prefix_obj['Prefix'].split('/')[-2]  # Get plant name from path
                plants.append(plant_name)
            
            logger.info(f"Found {len(plants)} plants for {species} on {date_str}: {plants}")
            return plants
            
        except Exception as e:
            logger.error(f"Error listing plants for {species} on {date_str}: {e}")
            return []
    
    def _is_valid_date(self, date_str: str) -> bool:
        """Check if a string represents a valid date format."""
        try:
            datetime.strptime(date_str, '%Y-%m-%d')
            return True
        except ValueError:
            return False
    
    def find_frame8_image_key(self, species: str, date_str: str, plant_name: str) -> Optional[str]:
        """
        Find the S3 key for the plant#_frame8.tif image for a plant.
        Falls back to highest available frame if frame8 doesn't exist.
        
        Returns:
            S3 key for frame 8 image (or highest frame) or None if not found
        """
        # Handle special case for Mullet (stored as "Dr. Mullet's Sorghum")
        if species.lower() == 'mullet':
            base_prefix = f"Dr. Mullet's Sorghum/{date_str}/{plant_name}/"
        else:
            base_prefix = f"{species}_dataset/{date_str}/{plant_name}/"
        
        try:
            # List objects in plant folder
            response = self.s3_client.list_objects_v2(
                Bucket=self.s3_bucket,
                Prefix=base_prefix
            )
            
            frame8_key = None
            highest_frame_key = None
            highest_frame_num = -1
            
            for obj in response.get('Contents', []):
                key = obj['Key']
                filename = key.split('/')[-1]
                
                # Check for frame8
                if f"{plant_name}_frame8.tif" in filename:
                    frame8_key = key
                    break
                
                # Track highest frame number as fallback
                if '_frame' in filename and filename.endswith('.tif'):
                    try:
                        # Extract frame number (e.g., plant1_frame7.tif -> 7)
                        frame_part = filename.split('_frame')[1].replace('.tif', '')
                        frame_num = int(frame_part)
                        if frame_num > highest_frame_num:
                            highest_frame_num = frame_num
                            highest_frame_key = key
                    except ValueError:
                        continue
            
            if frame8_key:
                return frame8_key
            elif highest_frame_key:
                logger.info(f"Frame 8 not found for {plant_name} on {date_str}, using frame{highest_frame_num} instead")
                return highest_frame_key
            else:
                logger.warning(f"No frame images found for {plant_name} on {date_str}")
                return None
            
        except Exception as e:
            logger.error(f"Error finding frame 8 image for {plant_name} on {date_str}: {e}")
            return None
    
    def check_plant_date_processed(self, species: str, plant_name: str, date_str: str) -> bool:
        """
        Check if a plant-date combination has already been processed by looking for existing files.
        
        Returns:
            True if already processed, False otherwise
        """
        try:
            # Check for key files that indicate processing is complete
            # Special case: Mullet uses "Mullet_result" (singular) instead of "Mullet_results"
            if species.lower() == 'mullet':
                prefix = f"results/Mullet_result/timeline_images/{plant_name}/{date_str}/"
            else:
                prefix = f"results/{species}_results/timeline_images/{plant_name}/{date_str}/"
            key_files = ["original.png", "mask.png"]
            
            # Check if ALL key files exist (both original.png and mask.png must exist)
            found_files = []
            for file_name in key_files:
                s3_key = f"{prefix}{file_name}"
                try:
                    self.s3_client.head_object(Bucket=self.s3_bucket, Key=s3_key)
                    found_files.append(file_name)
                except Exception:
                    # File doesn't exist
                    pass
            
            # Only return True if we found ALL key files (complete processing)
            if len(found_files) == len(key_files):
                logger.info(f"Found all required files {found_files} in {prefix} - {plant_name} on {date_str} already processed")
                return True
            elif len(found_files) > 0:
                # Partial processing - files exist but incomplete
                logger.info(f"Found partial files {found_files} in {prefix} - {plant_name} on {date_str} needs reprocessing")
                return False
            
            return False
            
        except Exception as e:
            logger.warning(f"Error checking if {plant_name} on {date_str} is already processed: {e}")
            return False

    def process_plant_date(self, species: str, plant_name: str, date_str: str) -> bool:
        """
        Process a single plant-date combination using pipeline_runner.
        """
        try:
            # Check if already processed
            if self.check_plant_date_processed(species, plant_name, date_str):
                logger.info(f"Skipping {plant_name} on {date_str} - already processed")
                print(f"Skipping {plant_name} on {date_str} - already processed")
                return True  # Return True since it's "successfully" skipped
            
            logger.info(f"Processing {plant_name} on {date_str}")
            
            # Find frame 8 image key
            frame8_key = self.find_frame8_image_key(species, date_str, plant_name)
            
            if frame8_key is None:
                logger.warning(f"Skipping {plant_name} on {date_str} - frame 8 image not available")
                return False
            
            # Import and use pipeline_runner via absolute package path
            project_root = Path(__file__).resolve().parents[1]
            project_root_str = str(project_root)
            if project_root_str not in sys.path:
                sys.path.insert(0, project_root_str)
            from backend.services.pipeline_runner import process_plant_image
            
            # Process using pipeline_runner
            logger.info(f"Running pipeline for {plant_name} on {date_str}")
            _ = process_plant_image(self.s3_bucket, frame8_key)

            # Track the processed date for this plant
            plant_id = f"{species}_{plant_name}"
            capture_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            self.processed_dates[plant_id].add(capture_date)
            logger.info(f"Tracked processed date {date_str} for plant {plant_id}")

            return True
            
        #     if result is None:
        #         logger.warning(f"Pipeline failed for {plant_name} on {date_str}")
        #         return False
            
        #     # Extract morphology results and save to specified S3 location
        #     if 'morphology_images' in result and result['morphology_images']:
        #         morphology_images = result['morphology_images']
                
        #         # Save each morphology feature to the specified S3 location
        #         for feature_name, image_data in morphology_images.items():
        #             if image_data is not None:
        #                 # Create the specified S3 key structure
        #                 s3_key = f"results/{species}_results/timeline_images/{plant_name}/morphology/{date_str}/{feature_name}.txt"
                        
        #                 # Save as text file (as specified in the requirement)
        #                 try:
        #                     import io
        #                     content = f"Feature: {feature_name}\nPlant: {plant_name}\nDate: {date_str}\nSpecies: {species}\n"
                            
        #                     # If it's a numpy array, add shape info
        #                     if hasattr(image_data, 'shape'):
        #                         content += f"Image Shape: {image_data.shape}\nImage Dtype: {image_data.dtype}\n"
                            
        #                     # Upload to S3
        #                     self.s3_client.upload_fileobj(
        #                         io.BytesIO(content.encode('utf-8')),
        #                         self.s3_bucket,
        #                         s3_key,
        #                         ExtraArgs={'ContentType': 'text/plain'}
        #                     )
        #                     logger.debug(f"Uploaded {feature_name} to {s3_key}")
                            
        #                 except Exception as e:
        #                     logger.warning(f"Failed to upload {feature_name}: {e}")
        #                     continue
                
        #         logger.info(f"Successfully processed and saved morphology for {plant_name} on {date_str}")
        #         return True
        #     else:
        #         logger.warning(f"No morphology results for {plant_name} on {date_str}")
        #         return False
            
        except Exception as e:
            logger.error(f"Error processing {plant_name} on {date_str}: {e}")
            return False
    
    def process_species(self, species: str) -> Dict[str, int]:
        """
        Process all plants and dates for a species.
        """
        logger.info(f"Starting processing for species: {species}")
        
        # Get all dates
        all_dates = self.list_dates_for_species(species)
        
        if not all_dates:
            logger.warning(f"No dates found for species {species}")
            return {"total": 0, "success": 0, "failed": 0}
        
        total_plants = 0
        successful_plants = 0
        failed_plants = 0
        
        # Process each date
        for date_str in all_dates:
            logger.info(f"Processing date: {date_str}")
            
            # Get plants for this date
            plants = self.list_plants_for_date(species, date_str)
            
            if not plants:
                logger.warning(f"No plants found for {species} on {date_str}")
                continue
            
            # Process each plant
            for plant_name in plants:
                total_plants += 1
                
                if self.process_plant_date(species, plant_name, date_str):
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
        
        logger.info(f"Completed processing for {species}. "
                   f"Total: {total_plants}, Success: {successful_plants}, Failed: {failed_plants}")
        
        return stats
    
    def process_plant_all_dates(self, species: str, plant_name: str) -> Dict[str, int]:
        """
        Process all dates for a specific plant.
        
        Args:
            species: Species name (e.g., 'Sorghum')
            plant_name: Plant name (e.g., 'plant1')
            
        Returns:
            Dictionary with processing statistics
        """
        logger.info(f"Processing all dates for {species} - {plant_name}")
        
        # Get all dates for this species
        dates = self.list_dates_for_species(species)
        
        if not dates:
            logger.warning(f"No dates found for {species}")
            return {"total": 0, "success": 0, "failed": 0}
        
        total_dates = len(dates)
        successful_dates = 0
        failed_dates = 0
        
        logger.info(f"Found {total_dates} dates for {species} - {plant_name}: {dates}")
        
        # Process each date for this plant
        for date_str in dates:
            logger.info(f"Processing {species} - {plant_name} on {date_str}")
            
            if self.process_plant_date(species, plant_name, date_str):
                successful_dates += 1
                logger.info(f"✓ Successfully processed {species} - {plant_name} on {date_str}")
            else:
                failed_dates += 1
                logger.warning(f"✗ Failed to process {species} - {plant_name} on {date_str}")
        
        # Final statistics
        stats = {
            "total": total_dates,
            "success": successful_dates,
            "failed": failed_dates
        }
        
        logger.info(f"Completed processing all dates for {species} - {plant_name}. "
                   f"Total: {total_dates}, Success: {successful_dates}, Failed: {failed_dates}")
        
        # Update plant dates in database
        logger.info(f"\n{'='*50}")
        logger.info("UPDATING PLANT DATES IN DATABASE")
        logger.info(f"{'='*50}")
        self.update_plant_dates_in_database()
        
        return stats
    
    def update_plant_dates_in_database(self):
        """Update the plant.dates_captured field in the database with processed dates."""
        if not self.db_session:
            logger.warning("Database connection not available, skipping date updates")
            return
        
        try:
            updated_plants = 0
            for plant_id, dates in self.processed_dates.items():
                if dates:  # Only update if we have dates
                    # Convert set to sorted list
                    dates_list = sorted(list(dates))
                    
                    # Get or create plant
                    plant = self.db_session.query(self.Plant).filter(self.Plant.id == plant_id).first()
                    
                    if plant:
                        # Update existing plant
                        if plant.dates_captured is None:
                            plant.dates_captured = dates_list
                        else:
                            # Merge with existing dates and remove duplicates
                            existing_dates = set(plant.dates_captured)
                            new_dates = existing_dates.union(dates)
                            plant.dates_captured = sorted(list(new_dates))
                        
                        logger.info(f"Updated plant {plant_id} with {len(dates_list)} new dates")
                    else:
                        # Create new plant (extract species from plant_id)
                        species = plant_id.split('_')[0] if '_' in plant_id else 'Unknown'
                        plant = self.Plant(
                            id=plant_id,
                            species=species,
                            dates_captured=dates_list
                        )
                        self.db_session.add(plant)
                        logger.info(f"Created new plant {plant_id} for species {species} with {len(dates_list)} dates")
                    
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
    
    def run(self) -> Dict[str, Dict[str, int]]:
        """
        Main execution method. Processes all species automatically.
        """
        logger.info("Starting morphological image generation process")
        
        # Get all species to process
        species_list = self.list_species_datasets()
        
        if not species_list:
            logger.error("No species datasets found")
            return {}
        
        # Process each species
        results = {}
        for species in species_list:
            logger.info(f"\n{'='*50}")
            logger.info(f"Processing species: {species}")
            logger.info(f"{'='*50}")
            
            stats = self.process_species(species)
            results[species] = stats
        
        # Summary
        logger.info(f"\n{'='*50}")
        logger.info("PROCESSING COMPLETE")
        logger.info(f"{'='*50}")
        
        total_processed = sum(stats['total'] for stats in results.values())
        total_success = sum(stats['success'] for stats in results.values())
        total_failed = sum(stats['failed'] for stats in results.values())
        
        logger.info(f"Overall Statistics:")
        logger.info(f"  Total plants processed: {total_processed}")
        logger.info(f"  Successful: {total_success}")
        logger.info(f"  Failed: {total_failed}")
        logger.info(f"  Success rate: {(total_success/total_processed*100):.1f}%" if total_processed > 0 else "N/A")
        
        # Update plant dates in database
        logger.info(f"\n{'='*50}")
        logger.info("UPDATING PLANT DATES IN DATABASE")
        logger.info(f"{'='*50}")
        self.update_plant_dates_in_database()
        
        return results


def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Generate morphological images from S3 plant data')
    parser.add_argument('--species', type=str, help='Species name (e.g., Sorghum)')
    parser.add_argument('--plant', type=str, help='Plant name (e.g., plant1)')
    parser.add_argument('--all-dates', action='store_true', 
                       help='Process all dates for the specified plant (requires --species and --plant)')
    
    args = parser.parse_args()
    
    generator = None
    try:
        # Create generator
        generator = ImageGenerator()
        
        # Check if processing specific plant across all dates
        if args.all_dates:
            if not args.species or not args.plant:
                logger.error("--all-dates requires both --species and --plant arguments")
                sys.exit(1)
            
            logger.info(f"Processing all dates for {args.species} - {args.plant}")
            stats = generator.process_plant_all_dates(args.species, args.plant)
            
            # Exit with error code if any failures
            if stats['failed'] > 0:
                logger.warning(f"Completed with {stats['failed']} failures")
                sys.exit(1)
            else:
                logger.info("All processing completed successfully!")
                sys.exit(0)
        
        # If species is specified, process only that species
        if args.species:
            logger.info(f"Processing only species: {args.species}")
            stats = generator.process_species(args.species)
            
            # Exit with error code if any failures
            if stats['failed'] > 0:
                logger.warning(f"Completed with {stats['failed']} failures")
                sys.exit(1)
            else:
                logger.info("All processing completed successfully!")
                sys.exit(0)
        
        # Default behavior: process all species
        results = generator.run()
        
        # Exit with error code if any failures
        total_failed = sum(stats['failed'] for stats in results.values())
        if total_failed > 0:
            logger.warning(f"Completed with {total_failed} failures")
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
        if generator:
            generator.cleanup()


if __name__ == "__main__":
    main()
