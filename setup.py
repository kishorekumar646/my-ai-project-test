from setuptools import setup, find_packages

setup(
    name="manisha",
    version="0.1.0",
    description="Personal AI assistant — Project Manisha",
    packages=find_packages(),
    python_requires=">=3.10",
    install_requires=[
        "anthropic>=0.40.0",
        "edge-tts>=6.1.9",
        "faster-whisper>=1.0.3",
        "sounddevice>=0.4.6",
        "numpy>=1.24.0",
        "mss>=9.0.0",
        "Pillow>=10.0.0",
        "pydantic>=2.5.0",
        "pydantic-settings>=2.2.0",
        "pyyaml>=6.0.1",
        "python-dotenv>=1.0.0",
        "rich>=13.7.0",
        "python-dateutil>=2.8.2",
        "aiofiles>=23.2.0",
    ],
    entry_points={
        "console_scripts": [
            "manisha=main:main",
        ]
    },
)
