#!/usr/bin/env python
"""
Merge photos in pairs for half-size printing on 4x6 prints.
Handles orientation matching and resolution differences.
"""

import os
import json
import sys
from pathlib import Path
from PIL import Image
from typing import List, Tuple, Dict


def get_image_files(directory: Path) -> List[Path]:
    """Get all image files from directory."""
    extensions = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".bmp", ".tiff", ".tif"}
    files = []
    for file in directory.iterdir():
        if file.is_file() and file.suffix.lower() in extensions:
            files.append(file)
    return sorted(files)


def get_orientation(img: Image.Image) -> str:
    """Determine if image is portrait or landscape."""
    width, height = img.size
    return "portrait" if height > width else "landscape"


def rotate_to_match_orientation(img: Image.Image, target_orientation: str) -> Image.Image:
    """Rotate image to match target orientation if needed."""
    current_orientation = get_orientation(img)
    if current_orientation != target_orientation:
        return img.rotate(90, expand=True)
    return img


def group_by_orientation(image_paths: List[Path]) -> Dict[str, List[Tuple[Path, int, int]]]:
    """Group images by orientation with their dimensions."""
    groups = {"portrait": [], "landscape": []}
    
    for path in image_paths:
        try:
            with Image.open(path) as img:
                orientation = get_orientation(img)
                groups[orientation].append((path, img.size[0], img.size[1]))
        except Exception as e:
            print(f"Warning: Could not process {path.name}: {e}")
    
    return groups


def merge_images(img1: Image.Image, img2: Image.Image, orientation: str) -> Image.Image:
    """Merge two images side by side (portrait) or top to bottom (landscape)."""
    # Resize img2 to match img1's dimensions
    if orientation == "portrait":
        # For portrait, stack horizontally (side by side)
        # Match heights
        if img1.height != img2.height:
            new_width = int(img2.width * img1.height / img2.height)
            img2 = img2.resize((new_width, img1.height), Image.Resampling.LANCZOS)
        
        # Create merged image
        merged_width = img1.width + img2.width
        merged_height = img1.height
        merged = Image.new("RGB", (merged_width, merged_height))
        merged.paste(img1, (0, 0))
        merged.paste(img2, (img1.width, 0))
    else:
        # For landscape, stack vertically (top to bottom)
        # Match widths
        if img1.width != img2.width:
            new_height = int(img2.height * img1.width / img2.width)
            img2 = img2.resize((img1.width, new_height), Image.Resampling.LANCZOS)
        
        # Create merged image
        merged_width = img1.width
        merged_height = img1.height + img2.height
        merged = Image.new("RGB", (merged_width, merged_height))
        merged.paste(img1, (0, 0))
        merged.paste(img2, (0, img1.height))
    
    return merged


def finalize_merged_image(img: Image.Image, orientation: str) -> Image.Image:
    """
    Downsample if needed and add padding to achieve 4x6 aspect ratio.
    Max resolution: 3648 × 5472 (portrait) or 5472 × 3648 (landscape)
    Target aspect ratio: 2:3 (portrait) or 3:2 (landscape)
    """
    # Determine max dimensions and target aspect ratio based on merged result
    # When portrait photos are stacked horizontally, result is landscape
    # When landscape photos are stacked vertically, result is portrait
    if orientation == "portrait":
        # Portrait photos stacked horizontally = landscape result
        max_width, max_height = 5472, 3648
        target_ratio = 3 / 2  # width / height
    else:
        # Landscape photos stacked vertically = portrait result
        max_width, max_height = 3648, 5472
        target_ratio = 2 / 3  # width / height
    
    width, height = img.size
    
    # Downsample if exceeds max resolution
    if width > max_width or height > max_height:
        scale = min(max_width / width, max_height / height)
        new_width = int(width * scale)
        new_height = int(height * scale)
        img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
        width, height = new_width, new_height
    
    # Calculate current aspect ratio
    current_ratio = width / height
    
    # Add padding to achieve target aspect ratio
    if abs(current_ratio - target_ratio) > 0.001:  # Not already correct ratio
        if current_ratio > target_ratio:
            # Too wide, add padding top and bottom
            target_height = int(width / target_ratio)
            padding_total = target_height - height
            padding_top = padding_total // 2
            padding_bottom = padding_total - padding_top
            
            padded = Image.new("RGB", (width, target_height), (255, 255, 255))
            padded.paste(img, (0, padding_top))
            return padded
        else:
            # Too tall, add padding left and right
            target_width = int(height * target_ratio)
            padding_total = target_width - width
            padding_left = padding_total // 2
            padding_right = padding_total - padding_left
            
            padded = Image.new("RGB", (target_width, height), (255, 255, 255))
            padded.paste(img, (padding_left, 0))
            return padded
    
    return img


def process_photos(input_dir: str):
    """Main processing function."""
    input_path = Path(input_dir)
    
    if not input_path.exists():
        print(f"Error: Directory {input_dir} does not exist")
        sys.exit(1)
    
    # Create output directory
    output_path = input_path / "merged_output"
    output_path.mkdir(exist_ok=True)
    
    # Get all image files
    image_files = get_image_files(input_path)
    
    if not image_files:
        print("No image files found in directory")
        sys.exit(1)
    
    print(f"Found {len(image_files)} images")
    
    # Group by orientation
    groups = group_by_orientation(image_files)
    
    # Track merged pairs and unmerged photos
    merged_pairs = []
    unmerged = []
    
    # Process each orientation group
    for orientation, images in groups.items():
        print(f"\nProcessing {len(images)} {orientation} images...")
        
        # Sort by resolution to pair similar sizes together
        images.sort(key=lambda x: x[1] * x[2])
        
        # Pair up images
        i = 0
        while i < len(images) - 1:
            path1, w1, h1 = images[i]
            path2, w2, h2 = images[i + 1]
            
            try:
                # Load images
                img1 = Image.open(path1)
                img2 = Image.open(path2)
                
                # Convert to RGB if needed
                if img1.mode != "RGB":
                    img1 = img1.convert("RGB")
                if img2.mode != "RGB":
                    img2 = img2.convert("RGB")
                
                # Ensure both are same orientation
                img1 = rotate_to_match_orientation(img1, orientation)
                img2 = rotate_to_match_orientation(img2, orientation)
                
                # Merge images
                merged = merge_images(img1, img2, orientation)
                
                # Finalize: downsample and add padding for 4x6 aspect ratio
                merged = finalize_merged_image(merged, orientation)
                
                # Save merged image
                output_filename = f"merged_{path1.stem}_{path2.stem}.jpg"
                output_file = output_path / output_filename
                merged.save(output_file, "JPEG", quality=95)
                
                merged_pairs.append({
                    "output": output_filename,
                    "photo1": path1.name,
                    "photo2": path2.name,
                    "orientation": orientation
                })
                
                print(f"  Merged: {path1.name} + {path2.name}")
                
                img1.close()
                img2.close()
                
                i += 2
                
            except Exception as e:
                print(f"  Error merging {path1.name} and {path2.name}: {e}")
                unmerged.append({"filename": path1.name, "reason": str(e)})
                i += 1
        
        # Handle leftover image if odd number - merge with blank
        if i == len(images) - 1:
            path1, w1, h1 = images[i]
            
            try:
                # Load the leftover image
                img1 = Image.open(path1)
                
                # Convert to RGB if needed
                if img1.mode != "RGB":
                    img1 = img1.convert("RGB")
                
                # Ensure correct orientation
                img1 = rotate_to_match_orientation(img1, orientation)
                
                # Create blank image matching size
                blank = Image.new("RGB", img1.size, (255, 255, 255))
                
                # Merge with blank
                merged = merge_images(img1, blank, orientation)
                
                # Finalize: downsample and add padding for 4x6 aspect ratio
                merged = finalize_merged_image(merged, orientation)
                
                # Save merged image
                output_filename = f"merged_{path1.stem}_blank.jpg"
                output_file = output_path / output_filename
                merged.save(output_file, "JPEG", quality=95)
                
                merged_pairs.append({
                    "output": output_filename,
                    "photo1": path1.name,
                    "photo2": "blank",
                    "orientation": orientation
                })
                
                print(f"  Merged: {path1.name} + blank")
                
                img1.close()
                
            except Exception as e:
                print(f"  Error merging {path1.name} with blank: {e}")
                unmerged.append({"filename": path1.name, "reason": str(e)})
    
    # Write manifest JSON
    manifest = {
        "merged_pairs": merged_pairs,
        "unmerged": unmerged,
        "total_input": len(image_files),
        "total_merged": len(merged_pairs) * 2,
        "total_unmerged": len(unmerged)
    }
    
    manifest_path = output_path / "merge_manifest.json"
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)
    
    print(f"\n=== Summary ===")
    print(f"Total images processed: {len(image_files)}")
    print(f"Merged pairs created: {len(merged_pairs)}")
    print(f"Images merged: {len(merged_pairs) * 2}")
    print(f"Unmerged images: {len(unmerged)}")
    print(f"\nOutput saved to: {output_path}")
    print(f"Manifest saved to: {manifest_path}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python merge_photos.py <directory_path>")
        sys.exit(1)
    
    process_photos(sys.argv[1])

