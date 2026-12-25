"""CI smoke check: print the mean of each readings file named on the command line."""
import sys
from calculator import average

for name in sys.argv[1:]:
    with open(name) as file:
        print(name, average([float(word) for word in file.read().split()]))
