import argparse
import logging
from collections.abc import Iterable
from pathlib import Path
from typing import Optional

from mung import NotationGraph

from .logger import logger
from .preprocessing.mung_path_loader import _get_name, load_mung_paths
from .preprocessing.pipeline import MuNGPreprocessingPipeline
from .preprocessing.snap_engines.utils import all_subclasses
from .score_graph.export.to_musicxml import (
    ErrorHandlingSettings,
    MusicXML_ExportEngine,
    MusicXML_ExportSettings,
)
from .score_graph.load.from_mung import MuNG_LoadEngine, MuNG_LoadSettings
from .utils import is_uuid_pair
from .score_graph.graph import SceneObject


DEFAULT_LOCAL_DIR_UFAL: Path = Path(
    "/home/mayer/public_html/mung-studio-simple-php-backend/documents"
)
DEFAULT_MUNG_FILE_NAME: str = "mung.xml"


def setup_logging(level: str) -> None:
    if level == "NONE":
        logging.disable()
        return

    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def normalize_class_name(name: str) -> str:
    return name.lower()


def normalize_class_names(
    names: Iterable[str], classes: Iterable[type[SceneObject]]
) -> set[type[SceneObject]]:
    output = set()
    for name in names:
        for c in classes:
            if normalize_class_name(name) == normalize_class_name(c.__name__):
                output.add(c)
                break
        else:
            raise ValueError(f"Class name {name} not specified in ScoreGraph")
    return output


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="MuNG to MusicXML Convertor",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    parser.add_argument(
        "input",
        type=str,
        help="Input MuNG file to process",
    )

    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["NONE", "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        help="Set the logging verbosity level",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Shorthand for --log-level DEBUG",
    )
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="Shorthand for --log-level WARNING",
    )

    parser.add_argument(
        "--output",
        "-o",
        help="Output file or dir",
    )
    parser.add_argument(
        "--save-preprocessed",
        help="Save preprocessed MuNG to output before conversion",
        action="store_true",
    )
    parser.add_argument(
        "--skip-broken-measure",
        action="store_true",
        help="Skips broken measures in export",
    )
    parser.add_argument(
        "--ignore-unclosed-spanners",
        action="store_true",
        help="Allow spanners (ties, slurs, beams etc.) to have no start or ending durable.",
    )
    mung_load_default_critical: list[str] = [
        c.__name__ for c in MuNG_LoadSettings().critical_class_types
    ]
    parser.add_argument(
        "-i",
        "--include-critical",
        nargs="*",
        default=mung_load_default_critical,
        help=(
            "Class names specified will be processed as critical during ScoreGraph loading. "
            "Class names can be specified in all lowercase, following ScoreGraph naming conventions. "
            "When construction of critical ScoreGraph class fails, the script crashes. "
            "For loading and conversion of predictions, using this argument empty is recommended "
            "- no classes will be processed as critical."
        ),
    )
    parser.add_argument(
        "-e",
        "--exclude-critical",
        nargs="+",
        help=(
            "Class names specified will be excluded from critical classes during ScoreGraph loading. "
            "Class names can be specified in all lowercase, following ScoreGraph naming conventions. "
        ),
        default=[],
    )

    args = parser.parse_args()

    if args.save_preprocessed and args.output is None:
        logger.warning("--save-preprocessed needs --output")

    # process critical classes
    all_c = all_subclasses(SceneObject)
    args.include_critical = normalize_class_names(args.include_critical, all_c)
    args.exclude_critical = normalize_class_names(args.exclude_critical, all_c)
    args.critical_class_types = args.include_critical - args.exclude_critical

    return args


def process_single_mung_to_musicxml(
    input_file: Path,
    output: Path | None = None,
    pipeline: MuNGPreprocessingPipeline | None = None,
    loader: MuNG_LoadEngine | None = None,
    exporter: MusicXML_ExportEngine | None = None,
    save_preprocessed: bool = False,
) -> None:
    if pipeline is None:
        pipeline = MuNGPreprocessingPipeline()
    if loader is None:
        loader = MuNG_LoadEngine()
    if exporter is None:
        exporter = MusicXML_ExportEngine()

    g = NotationGraph.from_file(input_file)
    g = pipeline(g)

    if save_preprocessed and output is not None:
        g.save_to_file(output.parent / f"prep_{output.stem}.mung")

    score = loader.load(g)

    if output is not None:
        exporter.export_to_file(score, output)
    else:
        _ = exporter.export(score)


def count_lines_in_file(file: Path) -> int:
    with open(file, "r") as f:
        num_lines = sum(1 for _ in f)
    return num_lines


def process_batch(
    batch_file: Path,
    output_dir: Path | None = None,
    pipeline: MuNGPreprocessingPipeline | None = None,
    loader: MuNG_LoadEngine | None = None,
    exporter: MusicXML_ExportEngine | None = None,
    save_preprocessed: bool = False,
) -> None:
    if pipeline is None:
        pipeline = MuNGPreprocessingPipeline()
    if loader is None:
        loader = MuNG_LoadEngine()
    if exporter is None:
        exporter = MusicXML_ExportEngine()

    if output_dir is not None:
        output_dir.mkdir(exist_ok=True, parents=True)

    for input_file in load_mung_paths(str(batch_file)):
        output_file = None
        if output_dir is not None:
            output_file = output_dir / f"{_get_name(input_file)}.musicxml"
        process_single_mung_to_musicxml(
            input_file,
            output_file,
            pipeline=pipeline,
            loader=loader,
            exporter=exporter,
            save_preprocessed=save_preprocessed,
        )


def wrap_local_file(
    name: str,
    local_dir: Path | None = None,
    file: str | None = DEFAULT_MUNG_FILE_NAME,
) -> Path:
    if local_dir is None:
        local_dir = DEFAULT_LOCAL_DIR_UFAL

    if file is not None:
        return local_dir / name / file
    else:
        return local_dir / name


def main() -> None:
    args = parse_args()

    # resolve log level
    if args.verbose:
        log_level = "DEBUG"
    elif args.quiet:
        log_level = "WARNING"
    else:
        log_level = args.log_level

    setup_logging(log_level)

    if is_uuid_pair(args.input.strip()):
        input_file = wrap_local_file(args.input)
    else:
        input_file = Path(args.input)

    if args.output is not None:
        args.output = Path(args.output)

    exporter = MusicXML_ExportEngine(
        MusicXML_ExportSettings(
            error_handling=ErrorHandlingSettings(
                skip_broken_measure=args.skip_broken_measure,
                permissive_unclosed_spanners=args.ignore_unclosed_spanners,
            )
        )
    )
    loader = MuNG_LoadEngine(MuNG_LoadSettings(args.critical_class_types))

    if input_file.suffix == ".txt":
        process_batch(
            input_file,
            args.output,
            loader=loader,
            exporter=exporter,
            save_preprocessed=args.save_preprocessed,
        )
    else:
        process_single_mung_to_musicxml(
            input_file,
            args.output,
            loader=loader,
            exporter=exporter,
            save_preprocessed=args.save_preprocessed,
        )


if __name__ == "__main__":
    main()
