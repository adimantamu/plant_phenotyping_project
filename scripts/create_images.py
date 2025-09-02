#!/usr/bin/env python3
"""
Morphological Image Generation Script

This script processes plant images from S3 to generate morphological analysis images
for all plants and dates. It uses the existing morphology.py logic and saves all
output images to AWS S3.

Usage:
    python create_images.py
"""

import os
import sys
import logging
from datetime import datetime, date
from pathlib import Path
from typing import Dict, List, Tuple, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('morphology_generation.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

class MorphologyImageGenerator:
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
            sys.exit(1)
            
        self.output_base_path = Path(output_base_path)
        self.s3_client = None
        self._init_s3_client()
        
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
            prefix = f"{species}_dataset/"
            response = self.s3_client.list_objects_v2(
                Bucket=self.s3_bucket,
                Prefix=prefix,
                Delimiter='/'
            )
            
            dates = []
            for prefix_obj in response.get('CommonPrefixes', []):
                print(prefix_obj)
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
            datetime.strptime(date_str, '%Y_%m_%d')
            return True
        except ValueError:
            return False
    
    def download_image_from_s3(self, key: str) -> Optional[bytes]:
        """Download an image from S3 and return as bytes."""
        try:
            response = self.s3_client.get_object(Bucket=self.s3_bucket, Key=key)
            image_data = response['Body'].read()
            return image_data
        except Exception as e:
            logger.error(f"Error downloading image {key}: {e}")
            return None
    
    def find_frame8_image(self, species: str, date_str: str, plant_name: str) -> Optional[bytes]:
        """
        Find and download the plant#_frame8.tif image for a plant.
        
        Returns:
            Frame 8 image bytes or None if not found
        """
        base_prefix = f"{species}_dataset/{date_str}/{plant_name}/"
        
        # Look for frame 8 image
        try:
            # List objects in plant folder
            response = self.s3_client.list_objects_v2(
                Bucket=self.s3_bucket,
                Prefix=base_prefix
            )
            
            frame8_key = None
            
            for obj in response.get('Contents', []):
                key = obj['Key']
                if f"{plant_name}_frame8.tif" in key:
                    frame8_key = key
                    break
            
            if not frame8_key:
                logger.warning(f"Frame 8 image not found for {plant_name} on {date_str}")
                return None
            
            # Download image
            frame8_img = self.download_image_from_s3(frame8_key)
            
            if frame8_img is None:
                logger.warning(f"Failed to download frame 8 image for {plant_name} on {date_str}")
                return None
            
            logger.info(f"Successfully downloaded frame 8 image for {plant_name} on {date_str}")
            return frame8_img
            
        except Exception as e:
            logger.error(f"Error finding frame 8 image for {plant_name} on {date_str}: {e}")
            return None
    
    def process_morphology(self, frame8_img_bytes: bytes, plant_name: str) -> Dict:
        """
        Process morphological analysis using the existing morphology.py logic.
        """
        try:
            # Import morphology processing
            sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
            from morphology import create_morphology_outputs
            
            # Convert bytes to numpy array for processing
            import numpy as np
            from PIL import Image
            import io
            
            # Convert bytes to PIL Image
            pil_image = Image.open(io.BytesIO(frame8_img_bytes))
            
            # Convert to numpy array
            img_array = np.array(pil_image)
            
            # Create a simple mask (you may want to implement proper mask generation)
            if len(img_array.shape) == 3:
                # Convert to grayscale for simple mask
                gray = np.mean(img_array, axis=2).astype(np.uint8)
                mask = (gray > 50).astype(np.uint8) * 255
            else:
                mask = img_array
            
            # Prepare data for morphology processing
            plant_data = {
                plant_name: {
                    "composite": img_array,
                    "mask": mask
                }
            }
            
            # Process morphology using the existing pipeline
            morphology_results = create_morphology_outputs(plant_data)
            
            if not morphology_results or plant_name not in morphology_results:
                logger.warning(f"No morphology results for {plant_name}")
                return {"images": {}}
            
            logger.info(f"Successfully processed morphology for {plant_name}")
            return morphology_results[plant_name]
            
        except Exception as e:
            logger.error(f"Error in morphology processing: {e}")
            return {"images": {}}
    
    def save_and_upload_images(self, species: str, plant_name: str, date_str: str, 
                             morphology_results: Dict) -> bool:
        """
        Extract images from morphology results and save/upload them to S3.
        """
        try:
            # Create local output directory structure
            output_dir = self.output_base_path / f"{species}_results" / "timeline_images" / plant_name / "morphology" / date_str
            output_dir.mkdir(parents=True, exist_ok=True)
            
            images = morphology_results.get('images', {})
            saved_count = 0
            uploaded_count = 0
            
            for feature_name, image_data in images.items():
                if image_data is not None:
                    try:
                        # Handle different image data types
                        if isinstance(image_data, str) and image_data.startswith("PLACEHOLDER"):
                            # Create placeholder text file
                            output_path = output_dir / f"{feature_name}.txt"
                            with open(output_path, 'w') as f:
                                f.write(f"Placeholder for {feature_name}\n")
                                f.write(f"Plant: {plant_name}\n")
                                f.write(f"Date: {date_str}\n")
                                f.write(f"Species: {species}\n")
                                f.write(f"Status: {image_data}\n")
                            
                            # Upload placeholder to S3
                            s3_key = f"results/{species}_results/timeline_images/{plant_name}/morphology/{date_str}/{feature_name}.txt"
                            self.upload_file_to_s3(output_path, s3_key)
                            uploaded_count += 1
                            
                        elif hasattr(image_data, 'shape'):  # NumPy array
                            # Save as image file
                            try:
                                from PIL import Image
                                if len(image_data.shape) == 2:  # Grayscale
                                    pil_image = Image.fromarray(image_data, mode='L')
                                else:  # RGB or other
                                    pil_image = Image.fromarray(image_data)
                                
                                output_path = output_dir / f"{feature_name}.png"
                                pil_image.save(output_path, 'PNG')
                                
                                # Upload image to S3
                                s3_key = f"results/{species}_results/timeline_images/{plant_name}/morphology/{date_str}/{feature_name}.png"
                                self.upload_file_to_s3(output_path, s3_key)
                                uploaded_count += 1
                                
                            except Exception as img_error:
                                logger.warning(f"Could not save {feature_name} as image: {img_error}")
                                # Fallback to text file
                                output_path = output_dir / f"{feature_name}.txt"
                                with open(output_path, 'w') as f:
                                    f.write(f"Image data for {feature_name}\n")
                                    f.write(f"Shape: {image_data.shape}\n")
                                    f.write(f"Dtype: {image_data.dtype}\n")
                                
                                # Upload text file to S3
                                s3_key = f"results/{species}_results/timeline_images/{plant_name}/morphology/{date_str}/{feature_name}.txt"
                                self.upload_file_to_s3(output_path, s3_key)
                                uploaded_count += 1
                        
                        else:
                            # Unknown data type - save as text
                            output_path = output_dir / f"{feature_name}.txt"
                            with open(output_path, 'w') as f:
                                f.write(f"Data for {feature_name}\n")
                                f.write(f"Type: {type(image_data)}\n")
                                f.write(f"Content: {str(image_data)[:100]}\n")
                            
                            # Upload text file to S3
                            s3_key = f"results/{species}_results/timeline_images/{plant_name}/morphology/{date_str}/{feature_name}.txt"
                            self.upload_file_to_s3(output_path, s3_key)
                            uploaded_count += 1
                        
                        saved_count += 1
                        
                    except Exception as e:
                        logger.warning(f"Error saving {feature_name}: {e}")
                        continue
            
            logger.info(f"Saved {saved_count} morphological outputs locally and uploaded {uploaded_count} to S3 for {plant_name} on {date_str}")
            return True
            
        except Exception as e:
            logger.error(f"Error saving morphology outputs for {plant_name} on {date_str}: {e}")
            return False
    
    def upload_file_to_s3(self, local_path: Path, s3_key: str) -> bool:
        """Upload a file to S3."""
        try:
            with open(local_path, 'rb') as file_obj:
                self.s3_client.upload_fileobj(file_obj, self.s3_bucket, s3_key)
            logger.debug(f"Uploaded {local_path} to S3: {s3_key}")
            return True
        except Exception as e:
            logger.error(f"Error uploading {local_path} to S3: {e}")
            return False
    
    def process_plant_date(self, species: str, plant_name: str, date_str: str) -> bool:
        """
        Process a single plant-date combination.
        """
        try:
            logger.info(f"Processing {plant_name} on {date_str}")
            
            # Download frame 8 image
            frame8_img = self.find_frame8_image(species, date_str, plant_name)
            
            if frame8_img is None:
                logger.warning(f"Skipping {plant_name} on {date_str} - frame 8 image not available")
                return False
            
            # Process morphology using existing logic
            morphology_results = self.process_morphology(frame8_img, plant_name)
            
            if not morphology_results or not morphology_results.get('images'):
                logger.warning(f"No morphology results for {plant_name} on {date_str}")
                return False
            
            # Extract images and upload to S3
            success = self.save_and_upload_images(
                species, plant_name, date_str, 
                morphology_results
            )
            
            return success
            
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
        
        return results


def main():
    """Main entry point."""
    try:
        # Create generator and run
        generator = MorphologyImageGenerator()
        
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


if __name__ == "__main__":
    main()
