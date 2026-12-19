import argparse

parser = argparse.ArgumentParser()
parser.add_argument('--format', choices=('csv', 'json'), default='json')
parser.add_argument('--limit', type=int, default=25)
print(parser.parse_args())
