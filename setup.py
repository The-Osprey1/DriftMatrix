"""Include sibling runtime resources without duplicating their source files."""
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py

RESOURCES = (
    "now_playing.ax", "now_playing-v2.2.ax", "now_playing-v2.3.ax", "now_playing-v2.4.ax",
    "now_playing-v2.5.ax", "now_playing-v2.5.1.ax",
    "now_playing-v2.6.ax", "now_playing-v2.7.ax", "ocean-v3.5.ax", "ocean-v3.5.1.ax",
    "ocean-v4.0.ax", "ocean-v5.0.ax", "ocean-v5.1.ax", "ocean-v5.2.ax",
    "ocean-v5.3.ax", "ocean-v5.4.ax", "ocean-v5.5.ax", "ocean-v5.6.ax", "ocean-v5.7.ax", "nightkeeper.ax",
    "sounds/evacuation-alarm-2.wav", "sounds/CREDITS.md",
    "drift_ecosystem.json", "drift_ecosystem.schema.json",
)


class RuntimeBuild(build_py):
    def get_source_files(self):
        return super().get_source_files() + list(RESOURCES)

    def find_package_modules(self, package, package_dir):
        return [item for item in super().find_package_modules(package, package_dir)
                if not item[1].startswith("test_")]

    def run(self):
        super().run()
        for name in RESOURCES:
            target = Path(self.build_lib) / name
            self.mkpath(str(target.parent))
            self.copy_file(name, str(target))

    def get_outputs(self, include_bytecode=1):
        return super().get_outputs(include_bytecode) + [str(Path(self.build_lib) / name) for name in RESOURCES]


setup(cmdclass={"build_py": RuntimeBuild})
