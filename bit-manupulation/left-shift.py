num = 42  # Binary: 101010
print("current binary:", bin(num))

# Set the bit at position 'n' (e.g., position 4)
n = 4
mask = 1 << n  # Shift 1 by 'n' positions to create the mask

# Use bitwise OR to set the bit at position n
num |= mask

print(f"Number with left bit shift at position {n} set: {num} new binary: ({bin(num)})")