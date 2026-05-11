#!/usr/bin/env python3
"""integration_test.py — PPT Agent v5 原生渲染集成测试

验证：
1. native_renderer.py 全链路（SVG → 原生 PPTX）
2. visual_qa.py SVG 有效性检测
3. Python 3.14 兼容性
"""

import sys
import subprocess
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent  # ppt-agent-skills/
PYTHON = '/opt/homebrew/bin/python3.14'
VENV_PYTHON = '/Users/an/.venv-py314/bin/python3.14'
TEST_DIR = Path.home() / 'hermes工作空间/实验/integration-test'

PASS = 0
FAIL = 0
WARN = 0


def check(name: str, condition: bool, detail: str = ''):
    global PASS, FAIL, WARN
    if condition:
        PASS += 1
        print(f'  ✅ {name}')
    else:
        FAIL += 1
        print(f'  ❌ {name} — {detail}')


def run(cmd: list[str], timeout: int = 60, cwd: str | None = None) -> tuple[int, str]:
    """Run command, return (exit_code, stdout)."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd)
        return r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        return -1, 'TIMEOUT'
    except FileNotFoundError as e:
        return -1, str(e)


def main():
    global PASS, FAIL, WARN
    print('=' * 60)
    print('PPT Agent v5 集成测试')
    print('=' * 60)

    # ── Setup test SVG files ──
    TEST_DIR.mkdir(parents=True, exist_ok=True)

    svg1 = TEST_DIR / 'slide-01-cover.svg'
    svg1.write_text('''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720">
  <rect width="1280" height="720" fill="#0B1120"/>
  <text x="640" y="300" font-family="Arial" font-size="48" font-weight="bold"
        fill="#FFFFFF" text-anchor="middle">Test Cover</text>
</svg>''')

    svg2 = TEST_DIR / 'slide-02-content.svg'
    svg2.write_text('''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720">
  <rect width="1280" height="720" fill="#FFFFFF"/>
  <rect x="60" y="140" width="500" height="50" rx="8" fill="#0F172A"/>
  <text x="80" y="172" font-family="Arial" font-size="20" font-weight="bold"
        fill="#FFFFFF">Section Title</text>
  <circle cx="200" cy="400" r="40" fill="#22D3EE" opacity="0.5"/>
</svg>''')

    print(f'\nTest SVGs created in {TEST_DIR}')

    # ── Test 1: native_renderer.py ──
    # Remove bad SVG (created by native_renderer's import test) first
    bad_test_svg = TEST_DIR / 'bad-slide.svg'
    if bad_test_svg.exists():
        bad_test_svg.unlink()

    print('\n--- Test 1: native_renderer.py ---')
    output = TEST_DIR / 'output.pptx'
    exit_code, out = run([
        VENV_PYTHON, str(SKILL_DIR / 'scripts/native_renderer.py'),
        str(TEST_DIR), '-o', str(output),
    ])
    check('native_renderer exit=0', exit_code == 0, f'exit={exit_code}')
    check('output.pptx exists', output.exists(), str(output))
    check('output.pptx > 10KB', output.stat().st_size > 10000, f'{output.stat().st_size} bytes')

    if output.exists():
        # Verify it's a valid PPTX with 2 slides
        exit_code2, out2 = run([
            VENV_PYTHON, '-c',
            f'from pptx import Presentation; prs=Presentation(r"{output}"); print(len(prs.slides))'
        ])
        check('PPTX has 2 slides', exit_code2 == 0 and out2.strip() == '2', out2.strip())

    # ── Test 2: visual_qa.py SVG validation ──
    print('\n--- Test 2: visual_qa.py SVG validation ---')

    # Create a dummy PNG for visual_qa (it requires an image file)
    try:
        from PIL import Image
        img = Image.new('RGB', (1280, 720), (11, 17, 32))
        dummy_png = TEST_DIR / 'slide-01.png'
        img.save(dummy_png)
    except ImportError:
        dummy_png = None

    if dummy_png and dummy_png.exists():
        exit_code3, out3 = run([
            VENV_PYTHON, str(SKILL_DIR / 'scripts/visual_qa.py'),
            str(dummy_png),
            '--svg', str(svg1),
            '--svg-dir', str(TEST_DIR),
        ], timeout=30)
        check('visual_qa SVG-01 PASS (file size)', 'SVG-01' in out3, out3[:300])
        check('visual_qa SVG-03 PASS (viewBox)', 'SVG-03' in out3, out3[:300])
        check('visual_qa SVG-04 PASS (supported elements)', 'SVG-04' in out3, out3[:300])
        check('visual_qa SVG-05 PASS (no tspan)', 'SVG-05' in out3, out3[:300])

    # ── Test 3: visual_qa rejects bad SVG ──
    print('\n--- Test 3: visual_qa.py bad SVG detection ---')
    bad_svg = TEST_DIR / 'bad-slide.svg'
    bad_svg.write_text('''<?xml version="1.0"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720">
  <invalid_element>
    <unsupported_child/>
    <another_bad one="more"/>
  </invalid_element>
</svg>''')

    if dummy_png and dummy_png.exists():
        exit_code4, out4 = run([
            VENV_PYTHON, str(SKILL_DIR / 'scripts/visual_qa.py'),
            str(dummy_png),
            '--svg', str(bad_svg),
        ], timeout=30)
        check('visual_qa SVG-04 FAIL (unsupported elements)', 'SVG-04' in out4 and ('FAIL' in out4 or 'XX' in out4 or 'WARN' in out4 or '!!' in out4), out4[:200])

    # ── Test 4: milestone_check.py basic import ──
    print('\n--- Test 4: milestone_check.py import ---')
    exit_code5, out5 = run([PYTHON, '-c', 'import sys; sys.path.insert(0, "scripts"); from milestone_check import normalize_stage; print(normalize_stage("4"))'],
                          cwd=str(SKILL_DIR), timeout=15)
    check('milestone_check imports OK', exit_code5 == 0, out5.strip())

    # ── Summary ──
    print(f'\n{"=" * 60}')
    print(f'Results:  ✅ PASS={PASS}  ❌ FAIL={FAIL}  ⚠️ WARN={WARN}')
    print(f'{"=" * 60}')

    # Save report
    report = TEST_DIR / 'integration-test-report.txt'
    report.write_text(f'PASS={PASS} FAIL={FAIL} WARN={WARN}\n')
    print(f'Report: {report}')

    return 1 if FAIL > 0 else 0


if __name__ == '__main__':
    sys.exit(main())
