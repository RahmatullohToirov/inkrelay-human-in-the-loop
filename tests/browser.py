"""Check file://, static hosting and the browser to Python round trip."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def check(browser, url, width, capture):
    tab = browser.new_page(viewport=dict(width=width, height=935))
    errors = []
    tab.on("pageerror", lambda exc: errors.append(str(exc)))
    tab.on(
        "response",
        lambda r: errors.append(str(r.status) + " " + r.url)
        if r.status >= 400
        else None,
    )
    tab.set_default_timeout(8000)
    tab.goto(url, timeout=40000)
    assert "Inkrelay — Human-in-the-Loop Learning" in tab.title()
    tab.evaluate("document.fonts.ready")
    at = tab.locator

    def fits():
        assert tab.evaluate("document.documentElement.scrollWidth <= innerWidth")

    fits()
    assert at("#strip button").count() == 8
    assert at("#stamp").inner_text() == "j"
    if capture and width == 1280:
        tab.screenshot(path=str(capture), full_page=True)
    tab.keyboard.press("Enter")
    assert "1 OF 8" in at("#number").inner_text().upper()
    at("#strip button").first.click()
    at("#play").click()
    at("#letter").fill("f")
    at("#change button").click()
    at("#skip").click()
    at("#strip button").nth(1).click()
    at("#letter").fill("K")
    at("#letter").press("Enter")
    tab.reload()
    assert "2 OF 8" in at("#number").inner_text().upper()
    for letter in "dhMgaG":
        if at("#stamp").inner_text() == letter:
            at("#yes").click()
        else:
            at("#letter").fill(letter)
            at("#change button").click()
    at("#finish").click()
    assert at("#outcome tbody tr").count() == 4
    assert "32 → 36" in at("#outcome h2").inner_text()
    fits()
    with tab.expect_download() as downloaded:
        at("#export").click()
    with TemporaryDirectory() as folder:
        path = Path(folder) / "review.json"
        downloaded.value.save_as(path)
        out = subprocess.check_output(
            [
                sys.executable,
                "-S",
                "-m",
                "study.desk",
                "replay",
                str(path.with_suffix(".db")),
                str(path),
            ],
            cwd=ROOT,
        )
        result = json.loads(out)
        assert result["matched"] == 8 and result["after"] == 36
    at("#revise").click()
    at("#skip").click()
    at("#finish").click()
    assert "32 → 35" in at("#outcome h2").inner_text()
    at("#reset").click()
    at("#policy").select_option("novelty")
    tab.wait_for_function(
        "document.querySelector('#policyNote').textContent.startsWith('Novelty')"
    )
    at("#writer").select_option("W12")
    tab.wait_for_function(
        "document.querySelector('#specimen').textContent.includes('W12')"
    )
    assert tab.url.endswith("#desk/W12/novelty")
    at("nav a").nth(1).click()
    at("#plot svg").wait_for()
    fits()
    assert at("#writers a").count() == 20
    assert at("#totals td").nth(1).inner_text() == "+33"
    at("#assumption").select_option("edits_only")
    assert at("#totals td").nth(1).inner_text() == "+24"
    at("#budget").press("Home")
    assert at("#totals td").nth(1).inner_text() == "0"
    at("#budget").press("End")
    assert at("#amount").inner_text() == "52"
    at("#assumption").select_option("accept_all")
    at("#resetChart").click()
    assert at("#amount").inner_text() == "8"
    at("#writers a").nth(2).click()
    at("#strip").wait_for()
    assert at("#writer").input_value() == "W14"
    assert at("#policy").input_value() == "learned"
    at("nav a").last.click()
    at("#method").wait_for()
    fits()
    at('nav a[href="transfer.html"]').click()
    at("#pair svg").first.wait_for()
    tab.evaluate("document.fonts.ready")
    fits()
    assert at("#byline").inner_text().startswith("W33")
    assert at("#pair strong").all_text_contents() == ["0", "0"]
    if capture and width == 1280:
        tab.screenshot(
            path=str(capture.with_name("transfer-preview.png")),
            clip={"x": 0, "y": 0, "width": 1280, "height": 839},
        )
    if width == 1280:
        # Cross-check the browser's actual transfer decisions on every queue, using
        # independent Python results for all four policies.
        import csv

        with (ROOT / "results/transfer/by-writer.tsv").open(encoding="utf-8") as f:
            expected = {
                row["writer"] + "/" + row["policy"]: [
                    int(row["net"]),
                    int(row["rescued"]),
                    int(row["broken"]),
                ]
                for row in csv.DictReader(f, delimiter="\t")
                if row["policy"] != "random"
            }
        actual = tab.evaluate("""() => Object.fromEntries(shift.pages.flatMap(p=>Object.keys(names).map(name=>{
          const v=score(p,name);
          return [p.writer+'/'+name,[v.after-v.before,v.changes.filter(c=>c.delta>0).length,v.changes.filter(c=>c.delta<0).length]];
        })))""")
        assert actual == expected
    at("#off").click()
    assert at("#pair strong").last.inner_text() == "Ü"
    at("#on").click()
    at("#next").click()
    tab.wait_for_function("location.hash.startsWith('#trace/transferred/all/')")
    next_case = at("#byline").inner_text()
    tab.reload()
    assert at("#byline").inner_text() == next_case
    at("#prev").click()
    tab.wait_for_function("location.hash.endsWith('/W33/37')")
    assert at("#pair strong").all_text_contents() == ["0", "0"]
    at("#tracePolicy").select_option("refitted")
    tab.wait_for_function("location.hash === '#trace/refitted/all'")
    at("#kind").select_option("harm")
    tab.wait_for_function("location.hash === '#trace/refitted/harm'")
    assert "lost" in at("#changeTitle").inner_text()
    at("#count").press("Home")
    assert at("#ranking td").nth(2).inner_text() == "0"
    at("#percent").press("End")
    assert at("#stress td").nth(1).inner_text() == "-8"
    at('a[href="#read/W14/transferred"]').click()
    at("#keyboard").wait_for()
    assert at("#keyboard button").count() == 45
    assert not at("#hint").inner_text()
    fits()
    at("#abstain").click()
    at("#back").click()
    for char in ["<", ">", "'", '"', "0", "¿", "Ü", "€"]:
        at("#keyboard").get_by_role("button", name=char, exact=True).click()
    assert at("#steps span").all_text_contents() == [
        "<",
        ">",
        "'",
        '"',
        "0",
        "¿",
        "Ü",
        "€",
    ]
    tab.reload()
    at("#advance").click()
    assert at("#keep").inner_text().endswith("<")
    at("#take").click()
    at("#back").click()
    at("#keep").click()
    at("#back").click()
    tab.reload()
    for char in "3áÁªÑ¿ÚÍ":
        at("#keyboard").get_by_role("button", name=char, exact=True).click()
    at("#advance").click()
    at("#summary").wait_for()
    fits()
    assert "8 matches" in at("#summary h2").inner_text()
    with tab.expect_download() as exported:
        at("#export").click()
    with TemporaryDirectory() as folder:
        path = Path(folder) / "two-pass.json"
        exported.value.save_as(path)
        cmd = [sys.executable, "-S", "-m", "study.desk"]
        db = str(path.with_suffix(".db"))
        first = json.loads(
            subprocess.check_output(cmd + ["replay", db, str(path)], cwd=ROOT)
        )
        again = json.loads(subprocess.check_output(cmd + ["show", db], cwd=ROOT))
        assert first == again and first["after"] == 35 and first["matched"] == 8
        assert first["revision"]["gained"] == 7
    at("#restart").click()
    at("#policy").select_option("margin")
    tab.wait_for_function("location.hash === '#read/W14/margin'")
    assert not at("#hint").inner_text()
    at('nav a[href="digits.html"]').click(timeout=40000)
    at("#glyph svg").wait_for(timeout=40000)
    tab.evaluate("document.fonts.ready")
    fits()
    if width == 1280:
        if capture:
            tab.screenshot(
                path=str(capture.with_name("digits-preview.png")),
                clip={"x": 0, "y": 0, "width": 1280, "height": 894},
            )
        data = ROOT / "results/digits"
        expected = [
            json.loads(s) for s in (data / "queries.jsonl").read_bytes().splitlines()
        ]
        actual = tab.evaluate("""() => {
            const records=[];
            for(const gallery of galleries) for(const p of penData.pages){
              for(const feedback of ["reference","unchecked"]) for(const policy of policies){
                const history=[],queries=[];
                for(let i=0;i<8;i++){
                  const q=ask(p.pool,gallery,policy,history);
                  queries.push({key:String(q.row.sample),prediction:q.prediction,rival:q.rival,margin:q.margin,distance:q.d});
                  history.push([q.row,feedback==="reference"?q.row.truth:q.prediction]);
                }
                const r=score(p,gallery,history);
                const steps=timeline(p,gallery,history).map(s=>({
                  writer:p.writer,gallery,policy,feedback,step:String(s.step),key:s.key,
                  prediction:s.prediction,answer:s.answer,changed:String(s.changes.length),
                  fixes:String(s.fixes),losses:String(s.losses),correct:String(s.after)
                }));
                records.push({writer:p.writer,gallery,policy,feedback,queries,steps,net:r.after-r.before});
              }
            }
            return records;
        }""")
        with (data / "by-writer.tsv").open(encoding="utf-8") as fp:
            totals = [
                float(r["net"])
                for r in csv.DictReader(fp, delimiter="\t")
                if r["policy"] != "random"
            ]
        with (data / "steps.tsv").open(encoding="utf-8") as fp:
            expected_steps = list(csv.DictReader(fp, delimiter="\t"))
        steps = [step for case in actual for step in case.pop("steps")]
        assert len(steps) == 1344 and steps == expected_steps
        assert len(actual) == len(expected) == len(totals) == 168
        for a, e, n in zip(actual, expected, totals, strict=True):
            assert a.pop("net") == n and a == e, (a, e, n)
    assert "5" in at("#accept").inner_text()
    at("#skip").click()
    at("#back").click()
    tab.keyboard.press("9")
    at("#accept").click()
    tab.reload()
    assert at("#step").inner_text() == "3 / 8"
    at("#example").click()
    at("#return").wait_for()
    assert "198 → 200" in at("#out h2").inner_text()
    assert "198 → 195" in at("#impact").inner_text()
    assert at("#effects .sample").all_inner_texts() == ["#103", "#135", "#193"]
    assert at("#export").count() == 0
    at("#final").click()
    assert at("#effects tbody tr").count() == 0
    at(".readings button").nth(2).click()
    assert "195 → 200" in at("#impact").inner_text()
    assert at("#effects tbody tr").count() == 5
    at("#allSteps").click()
    assert at("#effects tbody tr").count() == 2
    fits()
    at("#return").click()
    at("#step").wait_for()
    assert at("#writer").input_value() == "D01"
    assert at("#step").inner_text() == "3 / 8"
    for digit in "711124":
        at("#pad button").nth(int(digit)).click()
    assert "152 → 196" in at("#out h2").inner_text()
    assert at("#effects tbody tr").count() >= 44
    fits()
    at(".readings button").first.click()
    assert at(".readings button").first.get_attribute("aria-pressed") == "true"
    with tab.expect_download() as download:
        at("#export").click()
    with TemporaryDirectory() as folder:
        path = Path(folder) / "digit-review.json"
        download.value.save_as(path)
        db = str(path.with_suffix(".db"))
        result = json.loads(
            subprocess.check_output(cmd + ["replay", db, str(path)], cwd=ROOT)
        )
        assert result["matched"] == 8 and result["after"] == 196
        observed = tab.evaluate("""() => timeline(page,gallery,answers).map(s=>({
            ...s,changes:s.changes.map(c=>({
              target:c.r.sample,source:String(c.source),before:c.orig,after:c.after,
              truth:c.r.truth,delta:Number(c.after===c.r.truth)-Number(c.orig===c.r.truth)
            }))
        }))""")
        assert observed == result["steps"]
    at("#undo").click()
    assert at("#step").inner_text() == "8 / 8"
    at("#skip").click()
    assert "152 → 192" in at("#out h2").inner_text()
    at("#reset").click()
    at("#policy").select_option("novelty")
    at("#writer").select_option("D12")
    tab.reload()
    assert at("#writer").input_value() == "D12"
    assert at("#policy").input_value() == "novelty"
    assert at("#stats td").nth(3).inner_text() == "+165"
    assert at("#poolcheck td").nth(3).inner_text() == "-2"
    assert "UJI" in at("#poolTitle").inner_text()
    at("#unchecked").click()
    assert at("#stats td").nth(3).inner_text() == "+39"
    at("#swap").click()
    assert at("#stats td").nth(3).inner_text() == "-12"
    assert "Pen Digits" in at("#poolTitle").inner_text()
    assert at("#poolcheck td").nth(3).inner_text() == "-1"
    assert at("#poolcheck td").last.inner_text() == "+4"
    at("#ideal").click()
    assert at("#stats td").nth(3).inner_text() == "+16"
    at("#budget").press("Home")
    assert at("#stats td").nth(3).inner_text() == "0"
    fits()
    if width == 1280:
        # Switching galleries or inspecting a worked example must work offline
        # even when the browser refuses storage for a local file.
        tab.add_init_script("""Object.defineProperty(window,"sessionStorage",{
            get(){throw new Error("Storage disabled");}
        })""")
        tab.reload()
        at("#skip").click()
        at("#example").click()
        at("#return").click()
        at("#step").wait_for()
        assert at("#step").inner_text() == "2 / 8"
        at("#gallery").select_option("uji")
        assert at("#step").inner_text() == "1 / 8"
        at("#gallery").select_option("pen")
        assert at("#step").inner_text() == "2 / 8"
    assert not errors, errors
    tab.close()
    print("Passed", width)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=(ROOT / "docs/index.html").as_uri())
    parser.add_argument("--capture", type=Path)
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for width in [1280, 820, 390, 320]:
            check(browser, args.url, width, args.capture)
        browser.close()
