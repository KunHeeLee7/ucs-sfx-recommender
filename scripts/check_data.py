"""음원 목록의 빠진 칸과 잘못된 값을 찾고, 목표 대비 개수를 보여준다."""
import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = ["음원_ID", "파일명", "UCS_대분류", "출처", "원본_링크", "원작자", "라이선스",
            "설명_작성자", "원본_묶음", "판정", "상태"]
CHOICES = {"설명_작성자": {"원작자", "팀", "없음"}, "판정": {"명확", "애매"},
           "상태": {"수집", "검토완료", "제외"}}


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return [{k: (v or "").strip() for k, v in row.items() if k} for row in csv.DictReader(f)]


def check(root=ROOT):
    """(오류 목록, {(대분류, 출처): (현재, 목표)})를 돌려준다."""
    root = Path(root)
    categories = read_csv(root / "config" / "categories.csv")
    active = [c["UCS_대분류"] for c in categories if c["사용"] == "예"]
    plan = read_csv(root / "data" / "수집_계획.csv")
    clips = read_csv(root / "data" / "음원_목록.csv")
    errors, targets = [], {}

    for name, n in Counter(c["UCS_대분류"] for c in categories).items():
        if n > 1:
            errors.append(f"카테고리 중복: {name}")
    for p in plan:
        key = (p["UCS_대분류"], p["출처"])
        if not p["목표_개수"].isdecimal():
            errors.append(f"수집 계획 {key}: 목표_개수는 숫자여야 함")
            continue
        targets[key] = targets.get(key, 0) + int(p["목표_개수"])
    for name in active:
        if not any(category == name for category, _ in targets):
            errors.append(f"수집 계획 없음: {name}")

    planned_sources = {source for _, source in targets}
    seen = {"음원_ID": {}, "파일명": {}}
    group_category = {}
    for line, clip in enumerate(clips, start=2):
        for col in REQUIRED:
            if not clip.get(col):
                errors.append(f"{line}행: {col} 비어 있음")
        for col, allowed in CHOICES.items():
            if clip.get(col) and clip[col] not in allowed:
                errors.append(f"{line}행: {col} 값 '{clip[col]}' 사용 불가")
        for col, values in seen.items():
            value = clip.get(col)
            if value and value in values:
                errors.append(f"{line}행: {col} '{value}'이(가) {values[value]}행과 중복")
            elif value:
                values[value] = line
        category = clip.get("UCS_대분류")
        if category and category not in active:
            errors.append(f"{line}행: '{category}'은(는) 사용 중인 카테고리가 아님")
        if clip.get("출처") and clip["출처"] not in planned_sources:
            errors.append(f"{line}행: 출처 '{clip['출처']}'이(가) 수집 계획에 없음")
        if clip.get("설명_작성자") in {"원작자", "팀"} and not clip.get("설명"):
            errors.append(f"{line}행: 설명 비어 있음")
        license_name = clip.get("라이선스", "").upper().replace("-", " ")
        if clip.get("출처") == "Freesound" and license_name:
            if not (license_name.startswith("CC0") or license_name.startswith("CC BY")) \
                    or {"NC", "ND", "SA"} & set(license_name.split()):
                errors.append(f"{line}행: Freesound는 CC0 또는 CC BY만 사용")
        group = (clip.get("출처"), clip.get("원본_묶음"))
        if group[1] and category:
            first = group_category.setdefault(group, category)
            if first != category:
                errors.append(f"{line}행: 원본_묶음 '{group[1]}'에 {first}, {category}가 섞임")

    counts = Counter((c.get("UCS_대분류"), c.get("출처")) for c in clips if c.get("상태") != "제외")
    return errors, {k: (counts[k], n) for k, n in targets.items() if k[0] in active}


def main():
    errors, progress = check()
    for (category, source), (now, target) in progress.items():
        print(f"{category:<10} {source:<12} {now:>4} / {target}")
    print(f"합계 {sum(n for n, _ in progress.values())} / {sum(t for _, t in progress.values())}")
    print("\n".join(errors) if errors else "오류 없음")
    return 1 if errors else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    raise SystemExit(main())
