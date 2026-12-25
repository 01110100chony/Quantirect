"""Empacota os dois módulos nativos e recursos com caminhos relativos preservados."""

from pathlib import Path
from shutil import copytree, copy2, ignore_patterns
from setuptools import setup
from setuptools.command.build_py import build_py


class Build(build_py):
    def run(self):
        super().run()
        for name, recursos in {
            "Crivo": ["crivo", "data", "examples", "proofs", "evidence", "NOTICE.md", "lean-toolchain"],
            "QuantB3": ["quantb3", "formal", "examples", "evidence"],
        }.items():
            dest = Path(self.build_lib) / "crivoq" / "_nativos" / name
            dest.mkdir(parents=True, exist_ok=True)
            for r in recursos:
                src = Path("integracao") / name / r
                if src.is_file():
                    copy2(src, dest / r)
                else:
                    copytree(
                        src,
                        dest / r,
                        dirs_exist_ok=True,
                        ignore=ignore_patterns(".lake", "__pycache__", "*.pyc"),
                    )


setup(cmdclass={"build_py": Build})
