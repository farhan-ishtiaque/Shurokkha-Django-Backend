import os
import tempfile
from PIL import Image
import numpy as np
from django.core.management.base import BaseCommand
from django.conf import settings


class Command(BaseCommand):
    help = 'Pre-download and cache DeepFace models to avoid timeout during user registration'

    def add_arguments(self, parser):
        parser.add_argument(
            '--models',
            nargs='+',
            default=['VGG-Face', 'Facenet', 'OpenFace', 'DeepFace'],
            help='Specify which models to download (default: all common models)'
        )
        parser.add_argument(
            '--detectors',
            nargs='+',
            default=['opencv', 'mtcnn', 'retinaface'],
            help='Specify which face detectors to download (default: opencv, mtcnn, retinaface)'
        )

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('Starting DeepFace model pre-download...'))
        
        try:
            # Import DeepFace here to avoid import issues
            from deepface import DeepFace
            
            # Create dummy images for model initialization
            dummy_img_path1, dummy_img_path2 = self.create_dummy_images()
            
            # Download recognition models
            models_to_download = options['models']
            self.stdout.write(f"Downloading recognition models: {', '.join(models_to_download)}")
            
            for model_name in models_to_download:
                try:
                    self.stdout.write(f"  Downloading {model_name}...")
                    DeepFace.verify(
                        img1_path=dummy_img_path1,
                        img2_path=dummy_img_path2,
                        model_name=model_name,
                        enforce_detection=False  # Skip face detection for dummy images
                    )
                    self.stdout.write(self.style.SUCCESS(f"  ✓ {model_name} downloaded successfully"))
                except Exception as e:
                    self.stdout.write(self.style.WARNING(f"  ⚠ Failed to download {model_name}: {str(e)}"))
            
            # Download face detection models
            detectors_to_download = options['detectors']
            self.stdout.write(f"\nDownloading face detection models: {', '.join(detectors_to_download)}")
            
            for detector in detectors_to_download:
                try:
                    self.stdout.write(f"  Downloading {detector}...")
                    DeepFace.extract_faces(
                        img_path=dummy_img_path1,
                        detector_backend=detector,
                        enforce_detection=False
                    )
                    self.stdout.write(self.style.SUCCESS(f"  ✓ {detector} downloaded successfully"))
                except Exception as e:
                    self.stdout.write(self.style.WARNING(f"  ⚠ Failed to download {detector}: {str(e)}"))
            
            # Clean up dummy images
            self.cleanup_dummy_images(dummy_img_path1, dummy_img_path2)
            
            self.stdout.write(self.style.SUCCESS('\n🎉 Model pre-download completed!'))
            self.stdout.write('Face recognition should now work faster during user registration.')
            
        except ImportError:
            self.stdout.write(
                self.style.ERROR('DeepFace not found. Please install it: pip install deepface')
            )
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Error during model download: {str(e)}')
            )

    def create_dummy_images(self):
        """Create temporary dummy face images for model initialization"""
        # Create a simple face-like image (64x64 RGB)
        img_array = np.random.randint(0, 255, (64, 64, 3), dtype=np.uint8)
        img = Image.fromarray(img_array)
        
        # Create temporary files
        temp_dir = tempfile.gettempdir()
        dummy_img1 = os.path.join(temp_dir, 'dummy_face1.jpg')
        dummy_img2 = os.path.join(temp_dir, 'dummy_face2.jpg')
        
        img.save(dummy_img1)
        img.save(dummy_img2)
        
        return dummy_img1, dummy_img2

    def cleanup_dummy_images(self, *image_paths):
        """Remove temporary dummy images"""
        for img_path in image_paths:
            try:
                if os.path.exists(img_path):
                    os.remove(img_path)
            except Exception:
                pass  # Ignore cleanup errors

    def get_models_info(self):
        """Display information about available models"""
        self.stdout.write('\nAvailable Recognition Models:')
        models = ['VGG-Face', 'Facenet', 'Facenet512', 'OpenFace', 'DeepFace', 'DeepID', 'ArcFace', 'Dlib', 'SFace']
        for model in models:
            self.stdout.write(f"  - {model}")
        
        self.stdout.write('\nAvailable Face Detection Backends:')
        detectors = ['opencv', 'ssd', 'dlib', 'mtcnn', 'retinaface', 'mediapipe']
        for detector in detectors:
            self.stdout.write(f"  - {detector}")
