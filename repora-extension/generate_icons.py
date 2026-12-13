import os
import zlib
import struct
import math

def create_png(width, height, draw_func):
    raw_data = bytearray()
    for y in range(height):
        raw_data.append(0)  # Filter type None
        for x in range(width):
            r, g, b, a = draw_func(x, y, width, height)
            raw_data.extend([r, g, b, a])
            
    # PNG signature
    png = b'\x89PNG\r\n\x1a\n'
    
    # IHDR chunk
    ihdr_data = struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0)
    ihdr_crc = zlib.crc32(b'IHDR' + ihdr_data)
    png += struct.pack('>I', len(ihdr_data)) + b'IHDR' + ihdr_data + struct.pack('>I', ihdr_crc)
    
    # IDAT chunk
    compressed = zlib.compress(raw_data)
    idat_crc = zlib.crc32(b'IDAT' + compressed)
    png += struct.pack('>I', len(compressed)) + b'IDAT' + compressed + struct.pack('>I', idat_crc)
    
    # IEND chunk
    iend_crc = zlib.crc32(b'IEND')
    png += struct.pack('>I', 0) + b'IEND' + struct.pack('>I', iend_crc)
    return png

def repora_pixel(x, y, w, h):
    # Normalize coordinates to -1.0 to 1.0
    nx = (x / (w - 1)) * 2 - 1
    ny = (y / (h - 1)) * 2 - 1
    
    # Rounded card radius check (superellipse or rounded box)
    r_box = 0.85
    corner_radius = 0.35
    ax = abs(nx)
    ay = abs(ny)
    
    in_card = False
    if ax <= r_box and ay <= r_box:
        if ax <= (r_box - corner_radius) or ay <= (r_box - corner_radius):
            in_card = True
        else:
            dx = ax - (r_box - corner_radius)
            dy = ay - (r_box - corner_radius)
            if dx*dx + dy*dy <= corner_radius*corner_radius:
                in_card = True
                
    if not in_card:
        return 0, 0, 0, 0
        
    # Card background gradient (Royal Blue #2563eb to Deep Blue #1d4ed8)
    t = (ny + 1) / 2.0
    bg_r = int(37 * (1 - t) + 29 * t)
    bg_g = int(99 * (1 - t) + 78 * t)
    bg_b = int(235 * (1 - t) + 216 * t)
    
    dist_center = math.sqrt(nx*nx + ny*ny)
    
    # Center pivot
    if dist_center <= 0.12:
        return 30, 58, 138, 255
    if dist_center <= 0.16:
        return 255, 255, 255, 255
        
    # Compass needle North (points up)
    if ny < 0 and dist_center <= 0.65:
        width_at_y = -ny * 0.22
        if abs(nx) <= width_at_y:
            if nx >= 0:
                return 255, 255, 255, 255
            else:
                return 224, 231, 255, 255
                
    # Compass needle South (points down)
    if ny > 0 and dist_center <= 0.65:
        width_at_y = ny * 0.22
        if abs(nx) <= width_at_y:
            if nx >= 0:
                return 147, 197, 253, 255
            else:
                return 96, 165, 250, 255
                
    # Code bracket accents (left '<' and right '>')
    # Left bracket
    if -0.75 <= nx <= -0.4 and abs(ny) <= 0.35:
        expected_x = -0.7 + abs(ny) * 0.7
        if abs(nx - expected_x) <= 0.08:
            return 255, 255, 255, 240
            
    # Right bracket
    if 0.4 <= nx <= 0.75 and abs(ny) <= 0.35:
        expected_x = 0.7 - abs(ny) * 0.7
        if abs(nx - expected_x) <= 0.08:
            return 255, 255, 255, 240
            
    return bg_r, bg_g, bg_b, 255

os.makedirs('repora-extension/icons', exist_ok=True)
for size in [16, 32, 48, 128]:
    png_data = create_png(size, size, repora_pixel)
    with open(f'repora-extension/icons/icon{size}.png', 'wb') as f:
        f.write(png_data)
    print(f"Generated icon{size}.png ({size}x{size})")
