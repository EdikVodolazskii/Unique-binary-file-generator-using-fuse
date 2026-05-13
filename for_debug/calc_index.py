"""
Bijective Index Calculator

This utility computes the specific integer 'Index' required to generate a target
binary file structure. It reverses the mixed-radix decoding logic used by the
virtual filesystem generator to prove deterministic mapping.
"""

def get_index_for_file(sections):
    """
    Calculates the unique file index for a desired sequence of sections.

    The generator treats the file index as a large number and 'slices' it
    from left to right (Count -> Sec1 -> Sec2...). To reconstruct the index
    from a specific file structure, we must build the number from right to left
    (Last Section -> ... -> First Section -> Count).

    Args:
        sections (list): A list of dictionaries, where each dict represents a section:
                         {'tag': int, 'len': int, 'payload': int or bytes}

    Returns:
        int: The calculated index that will generate the specified file.
    """
    current_index = 0

    # Iterate through sections in reverse order to build the index from the bottom up.
    # We essentially wrap the inner-most data with outer layers.
    for sec in reversed(sections):
        tag = sec['tag']
        length = sec['len']
        payload = sec['payload']

        # Ensure payload is treated as an integer (Little Endian representation)
        if isinstance(payload, bytes):
            payload = int.from_bytes(payload, 'little')

        # 1. Encode Payload
        # We treat the payload as a number within a specific base (256^length).
        # We shift the current index to make space for this payload value.
        if length > 0:
            payload_space = pow(256, length)

            # Validation: Ensure the payload fits within the specified length
            if payload >= payload_space:
                print(f"ERROR: Payload {payload} exceeds capacity for length {length}")
                return

            # Reverse the generator logic:
            # Generator: index //= payload_space
            # Calculator: index = (index * payload_space) + payload
            current_index = (current_index * payload_space) + payload

        # 2. Encode Length (1 Byte)
        # Shift left by 8 bits (multiply by 256) and add the length value.
        current_index = (current_index * 256) + length

        # 3. Encode Tag (1 Byte)
        # Shift left by 8 bits and add the tag value.
        current_index = (current_index * 256) + tag

    # 4. Final Step: Encode Section Count (1 Byte)
    # This is the first byte decoded by the generator, so it is added last here
    # as the most significant byte.
    count = len(sections)
    current_index = (current_index * 256) + count

    return current_index


# --- TEST CONFIGURATION ---
# Define a target file structure to verify the generator's accuracy.
# Target Structure:
# 1. Section 1: Tag 0xAA (170), Length 2, Data: 0x11, 0x22
# 2. Section 2: Tag 0xBB (187), Length 4, Data: 0xDE, 0xAD, 0xBE, 0xEF

target_structure = [
    {'tag': 0xAA, 'len': 2, 'payload': bytes.fromhex("11 22")},
    {'tag': 0xBB, 'len': 4, 'payload': bytes.fromhex("DE AD BE EF")}
]

# Calculate the index
index = get_index_for_file(target_structure)

# Output instructions for verification
print(f"\n--- CALCULATION RESULT ---")
print(f"To generate this specific file, access:")
print(f"Z:\\file_{index}.bin")
print(f"\nVerification command (PowerShell):")
print(f'powershell -c "Format-Hex Z:\\file_{index}.bin"')