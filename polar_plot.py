"""Genera grafici polari scegliendo esplicitamente la variabile radiale."""
import argparse
from analizza_dati import analyze, DATA, REPORTS, POLAR_VARIABLES

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variable", required=True, choices=POLAR_VARIABLES,
                        help="Variabile da rappresentare; non viene selezionata automaticamente.")
    parser.add_argument("--data", type=str, default=str(DATA))
    parser.add_argument("--output", type=str, default=str(REPORTS))
    args = parser.parse_args()
    analyze(__import__('pathlib').Path(args.data), __import__('pathlib').Path(args.output), args.variable)
