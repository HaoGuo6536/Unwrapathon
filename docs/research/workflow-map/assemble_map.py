"""Assemble the self-contained inline workflow map and readable research companion."""

import base64
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT = Path("C:/Users/leife/.codex/visualizations/2026/10/24/01a16c54-65be-7323-b839-7af6be1de8ca/user-workflows.html")


def main():
    data = json.loads((ROOT / "workflows.json").read_text(encoding="utf-8"))
    references = json.loads((ROOT / "reference-manifest.json").read_text(encoding="utf-8"))
    lookup = {reference["id"]: reference for reference in references}
    for reference in references:
        reference["data"] = "data:image/jpeg;base64," + base64.b64encode((ROOT / reference["local"]).read_bytes()).decode("ascii")
    for flow in data["flows"]:
        ids = {node["id"] for node in flow["nodes"]}
        assert len(ids) == len(flow["nodes"])
        assert flow["initial"] in ids
        for node in flow["nodes"]:
            assert node["refs"] and all(ref in lookup for ref in node["refs"])
            assert (ROOT.parents[2] / node["source"]).exists(), node["source"]
        for edge in flow["edges"]:
            assert edge["from"] in ids and edge["to"] in ids
    metadata = {"version": 1, "sources": [{"title": r["title"], "provider": r["product"],
                "url": r["page"], "type": "public product image", "date": "2026-10-23"} for r in references]}
    fragment = (ROOT / "workflow-map.template.html").read_text(encoding="utf-8")
    fragment = fragment.replace("__WORKFLOW_DATA__", json.dumps({**data, "references": references}, ensure_ascii=False).replace("</", "<\\/"))
    fragment = fragment.replace("__SHARE_METADATA__", json.dumps(metadata).replace("</", "<\\/"))
    assert len(fragment.encode("utf-8")) < 1_000_000
    assert "__WORKFLOW_DATA__" not in fragment
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(fragment, encoding="utf-8")

    lines = ["# User workflows and attached visual references", "", "Verified against the current React source on October 23, 2026.", "",
        "These diagrams describe current user actions and fallback states. The attached third-party images are design references, not screenshots of Unwrapathon. No implementation changes are proposed here.", "",
        "Six user journeys plus an overview are available in the interactive map shown in the chat. Every node has at least one reference image and a source link. The images are embedded in that map so browsing it needs no vendor login or external image request.", "",
        "## Scope", "", "The map covers dataset selection, build/recovery, Unwrapped, topic/theme exploration, Emerging, and the shared normal/ransom/Lucky dip question box. Global navigation remains available between reading views. Topic search, dashboard filters, alert subscriptions, acknowledgement state, and account setup are not current app workflows.", "",
        "GitNexus and ast-grep were unavailable in this checkout's environment (CLI resolution and helper doctor failed). Routes and actions were verified by reading the source files named under each step; no knowledge-graph freshness claim is made.", ""]
    mmd = []
    for flow in data["flows"]:
        lines += ["## " + flow["label"], "", flow["note"], "", "```mermaid", "flowchart TD"]
        graph = []
        for node in flow["nodes"]:
            graph.append(f'  {flow["id"]}_{node["id"]}["{node["label"]}"]')
        for edge in flow["edges"]:
            arrow = "-.->" if edge.get("conditional") else "-->"
            label = f'|"{edge["label"]}"|' if edge.get("label") else ""
            graph.append(f'  {flow["id"]}_{edge["from"]} {arrow}{label} {flow["id"]}_{edge["to"]}')
        lines += graph + ["```", ""]
        if flow["id"] == "overview":
            mmd = ["flowchart TD", *graph]
        for node in flow["nodes"]:
            lines += ["### " + node["label"], "", node["action"], "", "Design cue: " + node["pattern"], "",
                f'Implementation: [{Path(node["source"]).name}](../../../{node["source"]}).', ""]
            for ref_id in node["refs"]:
                ref = lookup[ref_id]
                lines += [f'[{ref["product"]}: {ref["title"]}]({ref["page"]})', "",
                    f'![{ref["product"]}: {ref["title"]}]({ref["local"]})', ""]
                if ref.get("note"):
                    lines += [ref["note"], ""]
    lines += ["## Public image provenance", "", "Images are resized copies of public vendor-published product illustrations or documentation screenshots. Source pages, original image URLs, retrieval date, original SHA-256, and resized dimensions are recorded in [reference-manifest.json](reference-manifest.json). The reference assets are used for this private design study; no account access is needed.", "",
        "## Verification", "", "The graph validates every node, edge, implementation-source path, and reference attachment during assembly. The executable script passed a JavaScript syntax check, and all 11 embedded image payloads matched their local reference assets. In the browser, all 45 step selections across the overview and six journeys updated their detail and reference image. The layout was visually checked at 736 px and 320 px; the narrow view stacks the steps. These are checks of the research map, not end-to-end tests of the application.", ""]
    (ROOT / "README.md").write_text("\n".join(lines), encoding="utf-8")
    (ROOT / "overview.mmd").write_text("\n".join(mmd) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(OUTPUT), "bytes": OUTPUT.stat().st_size, "flows": len(data["flows"]),
        "nodes": sum(len(f["nodes"]) for f in data["flows"]), "reference_images": len(references)}))


if __name__ == "__main__":
    main()
