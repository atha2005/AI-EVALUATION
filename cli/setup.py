"""Package setup for the aievalpro CLI.

Install with:
    pip install -e cli/
"""

from setuptools import find_packages, setup

setup(
    name="aievalpro",
    version="0.1.0",
    description="AI Evaluation Platform CLI",
    packages=find_packages(where="."),
    python_requires=">=3.11",
    install_requires=[
        "click>=8.0",
        "httpx>=0.27",
        "rich>=13.0",
    ],
    entry_points={
        "console_scripts": [
            "aievalpro=aievalpro:cli",
        ],
    },
)
