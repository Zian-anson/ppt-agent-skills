#!/usr/bin/env python3
"""
native_renderer.py — PPT Agent v5 原生 PPTX 渲染器 + 配音 + 动画

将 SVG 文件批量转换为原生可编辑 PPTX。
整合 ppt-master 的 svg_to_pptx + svg_finalize + TTS 管线。

用法:
    python3 scripts/native_renderer.py <svg_dir> -o output.pptx
    python3 scripts/native_renderer.py <svg_dir> -o output.pptx --transition fade
    python3 scripts/native_renderer.py <svg_dir> -o output.pptx --tts-voice zh-CN-XiaoxiaoNeural
"""

import argparse
import sys
import tempfile
import shutil
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


def run_finalize_pipeline(svg_dir: Path, work_dir: Path) -> Path:
    """Run svg_finalize post-processing on SVG files."""
    from svg_finalize.flatten_tspan import flatten_text_with_tspans
    from svg_finalize.svg_rect_to_path import process_svg_file as fix_rounded_rects
    from xml.etree import ElementTree as ET

    svg_final = work_dir / 'svg_final'
    svg_final.mkdir(parents=True, exist_ok=True)

    svg_files = sorted(svg_dir.glob('*.svg'))
    for svg_file in svg_files:
        shutil.copy2(svg_file, svg_final / svg_file.name)

    for svg_file in sorted(svg_final.glob('*.svg')):
        tree = ET.parse(str(svg_file))
        flatten_text_with_tspans(tree)
        tree.write(str(svg_file), encoding='unicode', xml_declaration=False)
        fix_rounded_rects(svg_file, svg_file)

    return svg_final


def build_pptx(
    svg_dir: Path,
    output_path: Path,
    canvas_format: str = 'ppt169',
    transition: str = 'fade',
    animation: str = 'mixed',
) -> Path:
    """Build native PPTX from SVG files."""
    from svg_to_pptx.pptx_builder import create_pptx_with_native_svg

    svg_files = sorted(svg_dir.glob('*.svg'))
    if not svg_files:
        print(f'  ERROR: No SVG files found in {svg_dir}')
        return output_path

    print(f'  Format: {canvas_format}')
    print(f'  SVG files: {len(svg_files)}')
    print(f'  Transition: {transition}')
    print(f'  Animation: {animation}')

    create_pptx_with_native_svg(
        svg_files=svg_files,
        output_path=output_path,
        canvas_format=canvas_format,
        transition=transition,
        animation=animation,
        auto_advance=None,
        use_native_shapes=True,
    )

    print(f'  PPTX saved: {output_path}')
    return output_path


def run_tts(
    svg_dir: Path,
    output_path: Path,
    voice: str = 'zh-CN-XiaoxiaoNeural',
) -> None:
    """Generate TTS narration from SVG notes and embed into PPTX.

    Reads speaker notes from SVG sidecar files, generates audio
    using edge-tts, then embeds audio into the output PPTX.
    """
    import asyncio
    from xml.etree import ElementTree as ET

    # Collect notes from SVG files
    svg_files = sorted(svg_dir.glob('*.svg'))
    notes: dict[str, str] = {}

    for svg_file in svg_files:
        tree = ET.parse(str(svg_file))
        root = tree.getroot()
        # Try to find <desc> or <metadata> elements with notes
        ns = {'svg': 'http://www.w3.org/2000/svg'}
        desc = root.find('.//svg:desc', ns)
        if desc is not None and desc.text and desc.text.strip():
            notes[svg_file.stem] = desc.text.strip()

    if not notes:
        print('  No speaker notes found in SVGs (no <desc> elements). Skipping TTS.')
        return

    print(f'  Generating TTS narration for {len(notes)} slides (voice: {voice})...')
    audio_dir = output_path.parent / 'audio'
    audio_dir.mkdir(parents=True, exist_ok=True)

    from tts_backends.backend_edge import generate as tts_generate

    async def generate_all():
        for stem, text in sorted(notes.items()):
            audio_path = audio_dir / f'{stem}.mp3'
            print(f'    [{stem}] Generating audio ({len(text)} chars)...')
            await tts_generate(text, audio_path, voice=voice, rate='+0%')

    asyncio.run(generate_all())
    print(f'  Audio saved to: {audio_dir}')

    # Embed audio into PPTX
    from svg_to_pptx.pptx_narration import inject_narration
    audio_files: dict[str, Path] = {}
    for stem in sorted(notes.keys()):
        ap = audio_dir / f'{stem}.mp3'
        if ap.exists():
            audio_files[stem] = ap

    if audio_files:
        inject_narration(str(output_path), audio_files, voice)
        print(f'  Audio embedded into PPTX')
    else:
        print(f'  WARNING: No audio files found to embed')


def main():
    parser = argparse.ArgumentParser(
        description='Convert SVG files to native editable PPTX with optional TTS & animations',
    )
    parser.add_argument('svg_dir', type=str, help='Directory containing SVG files')
    parser.add_argument('-o', '--output', type=str, default='output.pptx',
                        help='Output PPTX path')
    parser.add_argument('--format', type=str, default='ppt169',
                        choices=['ppt169', 'ppt43', 'xhs'],
                        help='Canvas format')
    parser.add_argument('--transition', type=str, default='fade',
                        help='Slide transition effect (fade/push/wipe/split/etc)')
    parser.add_argument('--animation', type=str, default='mixed',
                        help='Per-element entrance animation (effect name/mixed/random/none)')
    parser.add_argument('--tts-voice', type=str, default=None,
                        help='TTS voice for narration (e.g. zh-CN-XiaoxiaoNeural)')
    parser.add_argument('--no-finalize', action='store_true',
                        help='Skip SVG finalize pipeline')

    args = parser.parse_args()

    svg_dir = Path(args.svg_dir)
    if not svg_dir.is_dir():
        print(f'ERROR: {args.svg_dir} is not a directory')
        return 1

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if args.no_finalize:
        build_pptx(
            svg_dir, output_path,
            canvas_format=args.format,
            transition=args.transition,
            animation=args.animation,
        )
    else:
        with tempfile.TemporaryDirectory(prefix='native_renderer_') as tmp:
            work_dir = Path(tmp)
            print(f'  Finalizing SVGs...')
            final_dir = run_finalize_pipeline(svg_dir, work_dir)
            build_pptx(
                final_dir, output_path,
                canvas_format=args.format,
                transition=args.transition,
                animation=args.animation,
            )

    # TTS narration (optional)
    if args.tts_voice:
        run_tts(svg_dir, output_path, voice=args.tts_voice)

    return 0


if __name__ == '__main__':
    sys.exit(main())
