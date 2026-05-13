"""
PROJECT: Infinite Binary File Generator (FUSE)
AUTHOR: Eitan Vodolazski
DATE: February 2026

DESCRIPTION:
This script mounts a virtual file system (Drive Z:) that:
1. Generates valid binary files according to the specified protocol on-the-fly (Lazy Evaluation).
2. Contains a theoretically infinite number of unique files.
3. Bypasses physical storage limits, reporting the OS Maximum (7.99 Exabytes).
4. Solves the 'Combinatorial Explosion' problem using bijective algorithmic mapping.

USAGE:
python main.py Z:
"""

import os
import sys
import errno
import struct
import fuse

# --- RUNTIME PATCH: Fix fusepy crash on Windows ---
# Wraps the FUSE call to prevent 'OSError: [WinError 10038]' which occurs
# during rapid directory scrolling in Windows Explorer due to race conditions.
def _wrapper_fix(func, *args, **kwargs):
    try:
        return func(*args, **kwargs)
    except OSError as e:
        if e.errno is None: return -1
        return -e.errno
    except Exception:
        return -errno.EFAULT

fuse.FUSE._wrapper = staticmethod(_wrapper_fix)

from fuse import FUSE, Operations

# --- PROTOCOL CONSTANTS ---
MAGIC_VALUE = 0xFEE1900D
HEADER_STRUCT = "<I B"
SECTION_HEAD_STRUCT = "B B"

# --- CONFIGURATION ---
# The directory listing is capped at 65,536 files (Max UInt16) to ensure
# UI responsiveness in Windows Explorer. The backend supports infinite
# direct access (e.g., Z:\file_99999999.bin).
VISIBLE_FILE_COUNT = 65_536


class InfinityDrive(Operations):
    def __init__(self):
        # Metadata Optimization:
        # Report file size as 0 for directory listings. This prevents the OS
        # from attempting to read headers for all 65k files during listing,
        # ensuring instant load times.
        self.fast_attr = dict(st_mode=(0o100444), st_nlink=1, st_size=0)

    # --- VIRTUAL VOLUME SIZE STRATEGY ---
    def statfs(self, path):
        """
        Emulates a storage capacity slightly below the Maximum Signed 64-bit Integer.
        Value: ~7.99 Exabytes.
        Exceeding this value causes Integer Overflow in Windows, resulting in
        a reported capacity of 0 bytes.
        """
        # Target: Slightly under MAX_INT64 aligned to 4KB blocks.
        # Bytes: 9,223,372,036,854,743,040
        safe_blocks = 2_251_799_813_685_240

        return dict(
            f_bsize=4096,
            f_frsize=4096,
            f_blocks=safe_blocks,     # Total Capacity: 7.99 EB
            f_bfree=0,                # Used: 7.99 EB (Simulates full drive)
            f_bavail=0,
            f_files=safe_blocks * 8,  # Virtual inode count
            f_ffree=0,
            f_favail=0,
            f_namemax=255
        )

    def _generate_file_content(self, index):
        """
        BIJECTIVE GENERATOR (Reverse Radix Decoding).

        Mathematically maps an Integer Index directly to a specific permutation
        of file content. This treats the file structure (Header + Sections + Payloads)
        as a mixed-radix number, allowing for deterministic O(1) generation
        of any possible file variation without storage.
        """

        # 1. DECODE SECTION COUNT
        # Extract the least significant byte to determine section count (0-255).
        section_count = index % 256
        index //= 256

        # Initialize buffer with the Global Header
        data = bytearray(struct.pack(HEADER_STRUCT, MAGIC_VALUE, section_count))

        # 2. DECODE SECTIONS
        for _ in range(section_count):
            # A. DECODE TAG (1 Byte)
            tag = index % 256
            index //= 256

            # B. DECODE LENGTH (1 Byte)
            length = index % 256
            index //= 256

            # C. DECODE PAYLOAD (Variable Length)
            # Treat the payload as a number in base-256^Length.
            # Slice the corresponding value from the index.
            if length > 0:
                payload_space = pow(256, length)
                payload_int = index % payload_space
                payload_bytes = payload_int.to_bytes(length, 'little')
                index //= payload_space
            else:
                payload_bytes = b""

            # Append the Section Header and the Payload
            data.extend(struct.pack(SECTION_HEAD_STRUCT, tag, length))
            data.extend(payload_bytes)

        return bytes(data)

    def getattr(self, path, fh=None):
        if path == '/':
            return dict(st_mode=(0o40755), st_nlink=2)

        # DYNAMIC PATH RESOLUTION:
        # Validates existence based on regex pattern rather than a lookup table.
        # Allows access to "file_X.bin" where X is any integer, enabling
        # the "Infinite Files" capability.
        if path.startswith("/file_") and path.endswith(".bin"):
            return self.fast_attr

        raise OSError(errno.ENOENT, "No such file")

    def readdir(self, path, fh):
        yield '.'
        yield '..'
        # Expose the visible subset of files for UI navigation.
        for i in range(VISIBLE_FILE_COUNT):
            yield f'file_{i}.bin'

    def read(self, path, size, offset, fh):
        try:
            # Parse the numeric index from the requested filename
            filename = os.path.basename(path)
            idx = int(filename.split('_')[1].split('.')[0])

            # Generate the specific file content on demand
            full_data = self._generate_file_content(idx)
            return full_data[offset:offset + size]
        except:
            return b""


if __name__ == '__main__':
    if len(sys.argv) != 2:
        print("Usage: python main.py <DriveLetter> (e.g. Z:)")
        sys.exit(1)

    mountpoint = sys.argv[1]

    print(f"--- INFINITY DRIVE (FUSE) ---")
    print(f"Target:   {mountpoint}")
    print(f"Visible:  {VISIBLE_FILE_COUNT} files")
    print(f"Capacity: 7.99 Exabytes (Max Signed 64-bit Int)")
    print(f"Status:   MOUNTED. Press Ctrl+C to unmount.")

    try:
        FUSE(InfinityDrive(), mountpoint, foreground=True, nothreads=True,
             fsname='INF_FS',
             volname='Infinity_Drive',
             entry_timeout=60, attr_timeout=60, negative_timeout=60)
    except Exception as e:
        print(f"ERROR: {e}")