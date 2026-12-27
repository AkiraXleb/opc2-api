"""Build the public beta in public-beta/ from the sources listed in config/public-beta.json."""
from build_beta import build_beta

if __name__ == "__main__":
    build_beta(public=True)
