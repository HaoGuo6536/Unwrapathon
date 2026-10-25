"""Atomic job state, immutable source snapshots, and exact completed-result replay."""

import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from unwrapathon.comparison.contracts import ExternalDocument
from unwrapathon.io import write_json_atomic

MODEL_DIAGNOSTIC_OUTPUT_BYTES = 256 * 1024


def digest(value):
    data = value if isinstance(value, bytes) else json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False,
    ).encode()
    return hashlib.sha256(data).hexdigest()


class ComparisonStore:
    def __init__(self, root, cache=None):
        self.root = Path(root).resolve()
        self.cache = Path(cache).resolve() if cache else self.root.parent / "cache/comparison"

    def directory(self, dataset, request_id):
        if not re.fullmatch(r"[a-z0-9_]{1,64}", dataset) or not re.fullmatch(r"[0-9a-f]{32}", request_id):
            raise ValueError("Invalid comparison identity")
        target = self.root / dataset / "comparisons" / request_id
        if target.resolve() != target.absolute():
            raise ValueError("Comparison symlinks are not supported")
        return target

    def save(self, job):
        write_json_atomic(self.directory(job["dataset"], job["id"]) / "status.json", job)

    def save_input(self, job, snapshot):
        path = self.directory(job["dataset"], job["id"]) / "input.json"
        self._immutable(path, json.dumps(snapshot, ensure_ascii=False).encode())

    def model_attempt(self, job, attempt, number):
        """Keep bounded transport evidence locally, separate from published profiles."""
        directory = self.directory(job["dataset"], job["id"])
        record = {"schema_version": 1, "job_id": job["id"], "dataset": job["dataset"],
                  "kind": job["kind"], "attempt_number": number,
                  "input_fingerprint": job["input_fingerprint"],
                  "input_snapshot_sha256": digest((directory / "input.json").read_bytes()),
                  "settings_sha256": digest(job["settings"])}
        # The adapter supplies only these values; never persist SDK objects, headers,
        # exception messages, credentials or environment dictionaries.
        for key in ("record_kind", "requested_model", "model", "status", "error_class"):
            value = attempt.get(key)
            record[key] = value[:200] if isinstance(value, str) else None
        for key in ("schema_sha256", "prompt_sha256", "payload_sha256", "response_sha256"):
            value = attempt.get(key)
            record[key] = value if isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) else None
        for key in ("started_at", "completed_at", "input_tokens", "output_tokens"):
            value = attempt.get(key)
            record[key] = value if type(value) in (int, float) else None
        record["usage_available"] = attempt.get("usage_available") is True
        repair = attempt.get("repair_context")
        record["repair_context"] = [item[:1000] for item in repair[:10] if isinstance(item, str)] if isinstance(repair, list) else None
        record["repair_context_sha256"] = digest(repair) if repair is not None else None
        record["repair_context_truncated"] = record["repair_context"] != repair
        output = attempt.get("output_text")
        raw = output.encode("utf-8") if isinstance(output, str) else None
        record.update(output_text=raw[:MODEL_DIAGNOSTIC_OUTPUT_BYTES].decode("utf-8", errors="ignore") if raw is not None else None,
                      output_text_sha256=digest(raw) if raw is not None else None,
                      output_text_bytes=len(raw) if raw is not None else 0,
                      output_text_truncated=raw is not None and len(raw) > MODEL_DIAGNOSTIC_OUTPUT_BYTES)
        data = json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
        sha = digest(data)
        self._immutable(directory / "diagnostics" / "model-attempts" / (sha + ".json"), data)
        return sha

    @staticmethod
    def _immutable(path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with path.open("xb") as stream:
                stream.write(data)
        except FileExistsError:
            if path.read_bytes() != data:
                raise ValueError("Immutable snapshot conflict")

    def source(self, document, raw):
        if not re.fullmatch(r"[0-9a-f]{64}", document.source_id):
            raise ValueError("Invalid source identity")
        if digest(raw) != document.raw_hash or digest(document.text.encode()) != document.text_hash:
            raise ValueError("Invalid source hashes")
        folder = self.cache / "sources" / document.source_id
        self._immutable(folder / "response.bin", raw)
        self._immutable(folder / "document.json", document.model_dump_json().encode())

    def validate_result(self, result):
        for value in result.get("documents", []):
            doc = ExternalDocument.model_validate(value)
            if not re.fullmatch(r"[0-9a-f]{64}", doc.source_id):
                raise ValueError("Invalid source identity")
            folder = self.cache / "sources" / doc.source_id
            stored = ExternalDocument.model_validate_json((folder / "document.json").read_text("utf-8"))
            if (stored != doc or digest((folder / "response.bin").read_bytes()) != doc.raw_hash
                    or digest(doc.text.encode()) != doc.text_hash
                    or result["source_manifest"].get(doc.source_id) != doc.text_hash):
                raise ValueError("Comparison source snapshot failed integrity check")
            if doc.publisher_identity_hash:
                identity_hash = doc.publisher_identity_hash
                if not re.fullmatch(r"[0-9a-f]{64}", identity_hash):
                    raise ValueError("Invalid publisher identity hash")
                raw = (self.cache / "app-identity" / (identity_hash + ".json")).read_bytes()
                data = json.loads(raw)[str(doc.app_id)]["data"]
                expected = (urlsplit(data["website"]).hostname or "").removeprefix("www.")
                actual = (urlsplit(doc.url).hostname or "").removeprefix("www.")
                if digest(raw) != identity_hash or not expected or expected != actual:
                    raise ValueError("Publisher association snapshot failed integrity check")

    def all_jobs(self):
        if not self.root.is_dir():
            return []
        jobs = []
        for path in self.root.glob("*/comparisons/*/status.json"):
            try:
                job = json.loads(path.read_text("utf-8"))
                if path.parent != self.directory(job["dataset"], job["id"]):
                    continue
                jobs.append(job)
            except (ValueError, OSError, KeyError):
                continue
        return jobs
