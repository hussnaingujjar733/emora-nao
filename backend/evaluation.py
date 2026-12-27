import csv
import hashlib
import io
import json
import logging
import os
from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass
from hmac import compare_digest
from pathlib import Path
from random import Random
from secrets import randbits, token_urlsafe
from statistics import mean
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Header, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .store import EventStore

logger = logging.getLogger(__name__)

Choice = Literal["joy", "concern", "surprise", "excitement", "sadness", "neutral", "unclear"]
Mode = Literal["rehearsal", "study"]
STRATEGIES = ("fixed", "targeted")
PARTICIPANT_CODES = tuple(f"P{number:02d}" for number in range(1, 11))
INVITATION_COOKIE = "emora_evaluation_invite"


class StudySchema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Clip(StudySchema):
    expression: Choice
    view: str = Field(pattern=r"^[a-z][a-z0-9-]{0,31}$")
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source: str = Field(min_length=1, max_length=100)


class Trial(StudySchema):
    first: UUID
    fixed: UUID
    repairs: dict[Choice, UUID]


class Manifest(StudySchema):
    version: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,79}$")
    purpose: Mode
    basis: str = Field(min_length=1, max_length=500)
    choices: list[Choice] = Field(min_length=3, max_length=7)
    clips: dict[UUID, Clip] = Field(min_length=4, max_length=160)
    trials: list[Trial] = Field(min_length=4, max_length=80)

    @model_validator(mode="after")
    def check_layout(self):
        if len(set(self.choices)) != len(self.choices) or "unclear" not in self.choices:
            raise ValueError("Provide unique response choices, including unclear.")
        if len({trial.first for trial in self.trials}) != len(self.trials):
            raise ValueError("Each trial needs a distinct initial clip.")
        counts = defaultdict(int)
        for trial in self.trials:
            first = self.clips.get(trial.first)
            if first is None or first.expression not in self.choices or first.expression == "unclear":
                raise ValueError("Each initial clip must have a target among the choices.")
            stratum = (first.expression, first.view)
            counts[stratum] += 1
            if (trial.first == trial.fixed or not trial.repairs
                    or any(choice == first.expression or choice not in self.choices or choice == "unclear"
                           for choice in trial.repairs)
                    or any(clip in {trial.first, trial.fixed} for clip in trial.repairs.values())):
                raise ValueError("Provide distinct fixed and targeted alternate clips for named misreadings.")
            for alternate_id in (trial.fixed, *trial.repairs.values()):
                alternate = self.clips.get(alternate_id)
                if alternate is None or (alternate.expression, alternate.view) != stratum:
                    raise ValueError("Alternate clips must match the initial clip's target and camera view.")
                if alternate.sha256 == first.sha256 or (alternate_id != trial.fixed
                        and alternate.sha256 == self.clips[trial.fixed].sha256):
                    raise ValueError("Initial and alternate clips must differ in media content.")
        if any(count % 2 for count in counts.values()):
            raise ValueError("Use an even number of initial clips for each expression and camera view.")
        return self


@dataclass(frozen=True)
class Pack:
    manifest: Manifest
    directory: Path
    digest: str

    @classmethod
    def load(cls, path: Path, purpose: Mode):
        raw = path.read_bytes()
        manifest = Manifest.model_validate_json(raw)
        if manifest.purpose != purpose:
            raise ValueError("The evaluation pack purpose does not match the requested mode.")
        for clip_id, clip in manifest.clips.items():
            media = path.parent / f"{clip_id}.webm"
            try:
                size = media.stat().st_size
            except FileNotFoundError as error:
                logger.exception("Evaluation clip missing during pack load: version=%s clip_id=%s path=%s",
                                 manifest.version, clip_id, media)
                raise ValueError(f"Missing media for evaluation clip {clip_id}: {media}") from error
            if size == 0:
                logger.error("Evaluation clip is empty during pack load: version=%s clip_id=%s path=%s",
                             manifest.version, clip_id, media)
                raise ValueError(f"Empty media for evaluation clip {clip_id}: {media}")
            try:
                with media.open("rb") as source:
                    checksum = hashlib.file_digest(source, "sha256").hexdigest()
            except OSError:
                logger.exception("Unable to read evaluation clip during pack load: version=%s clip_id=%s path=%s",
                                 manifest.version, clip_id, media)
                raise
            if checksum != clip.sha256:
                logger.error("Evaluation clip checksum mismatch during pack load: version=%s clip_id=%s path=%s",
                             manifest.version, clip_id, media)
                raise ValueError(f"Media checksum mismatch for evaluation clip {clip_id}.")
        logger.info("Loaded evaluation pack: version=%s purpose=%s clips=%s media_dir=%s",
                    manifest.version, manifest.purpose, len(manifest.clips), path.parent)
        return cls(manifest, path.parent, hashlib.sha256(raw).hexdigest())


class Observation(StudySchema):
    trial: int = Field(ge=1, strict=True)
    stage: Literal[1, 2]
    answer: Choice | None = None
    confidence: int | None = Field(default=None, ge=1, le=5, strict=True)
    playback_failed: bool = Field(default=False, strict=True)

    @model_validator(mode="after")
    def check_observation(self):
        if self.playback_failed != (self.answer is None) or (self.playback_failed and self.confidence is not None):
            raise ValueError("Submit a guess or a playback failure.")
        return self


class InvitationIssue(StudySchema):
    consent_confirmed: bool = Field(default=False, strict=True)


class InvitationRedemption(StudySchema):
    code: str = Field(pattern=r"^P(?:0[1-9]|10)$")
    invitation: str = Field(pattern=r"^[a-zA-Z0-9_-]{32}$")


def invitation_digest(invitation: str) -> str:
    return hashlib.sha256(invitation.encode()).hexdigest()


def make_trials(manifest: Manifest, allocation: int, seed: int):
    groups = defaultdict(list)
    for trial in manifest.trials:
        clip = manifest.clips[trial.first]
        groups[clip.expression, clip.view].append(trial)
    scheduled = []
    for group in groups.values():
        for index, trial in enumerate(group):
            scheduled.append({"trial": trial.model_dump(mode="json"),
                              "strategy": STRATEGIES[(index + allocation) % len(STRATEGIES)]})
    Random(seed).shuffle(scheduled)
    return scheduled


def public_state(run: dict, pack: Pack):
    trials = run["trials"]
    current = run["cursor"]
    state = {"id": run["id"], "mode": pack.manifest.purpose, "trial": current + 1,
             "total": len(trials), "choices": pack.manifest.choices, "complete": current == len(trials)}
    if "participant_code" in run:
        state["participant_code"] = run["participant_code"]
    if state["complete"]:
        return state
    entry = trials[current]
    stage = 2 if "first" in entry else 1
    clip = entry["second_clip"] if stage == 2 else entry["trial"]["first"]
    return {**state, "stage": stage, "media": f"/api/evaluation/runs/{run['id']}/media/{clip}"}


def record(run: dict, pack: Pack, observation: Observation):
    state = public_state(run, pack)
    if state["complete"] or (observation.trial, observation.stage) != (state["trial"], state["stage"]):
        raise HTTPException(409, "This trial changed. Refresh its saved progress.")
    if observation.answer is not None and observation.answer not in pack.manifest.choices:
        raise HTTPException(422, "Choose one of the study's response options.")
    entry = run["trials"][run["cursor"]]
    if observation.playback_failed:
        entry["failed_stage"] = observation.stage
        run["cursor"] += 1
        return
    guess = {"label": observation.answer, "confidence": observation.confidence}
    if observation.stage == 2:
        entry["second"] = guess
        run["cursor"] += 1
        return
    trial = entry["trial"]
    first = pack.manifest.clips[UUID(trial["first"])]
    alternate = trial["repairs"].get(observation.answer)
    entry.update(first=guess, second_clip=trial["fixed"], decision="fixed")
    if observation.answer == first.expression:
        entry["decision"] = "matched_filler"
    elif observation.answer == "unclear":
        entry["decision"] = "unclear_fallback"
    elif entry["strategy"] == "targeted":
        if alternate is not None:
            entry.update(second_clip=alternate, decision="confusion_match")
        else:
            entry["decision"] = "unmapped_fallback"


def report_rows(runs: list[dict], pack: Pack):
    for run in runs:
        for index, entry in enumerate(run["trials"], start=1):
            if "first" not in entry and "failed_stage" not in entry:
                continue
            initial = entry["trial"]["first"]
            clip = pack.manifest.clips[UUID(initial)]
            first, second = entry.get("first", {}), entry.get("second", {})
            delivered = entry.get("second_clip")
            yield {
                "run_id": run["id"], "mode": pack.manifest.purpose, "study_version": pack.manifest.version,
                "manifest_sha256": pack.digest, "assignment_seed": run["seed"],
                "trial": index, "view": clip.view, "intended": clip.expression, "strategy": entry["strategy"],
                "decision": entry.get("decision"), "first_clip": initial, "first_source": clip.source,
                "first_answer": first.get("label"), "first_confidence": first.get("confidence"),
                "second_clip": delivered, "second_source": pack.manifest.clips[UUID(delivered)].source if delivered else None,
                "second_answer": second.get("label"),
                "second_confidence": second.get("confidence"), "failed_stage": entry.get("failed_stage"),
                **({"participant_code": run["participant_code"]} if "participant_code" in run else {}),
            }


def summarise(rows: list[dict], choices: list[Choice], targets: list[Choice]):
    metrics = {arm: {"initial": 0, "initial_correct": 0, "eligible": 0, "recovered": 0} for arm in STRATEGIES}
    paired = defaultdict(lambda: {arm: [] for arm in STRATEGIES})
    confusion = {stage: {target: dict.fromkeys(choices, 0) for target in targets}
                 for stage in ("first", "second")}
    performance_by_view = defaultdict(lambda: {arm: {"eligible": 0, "recovered": 0} for arm in STRATEGIES})
    for row in rows:
        intended = row["intended"]
        for stage, matrix in confusion.items():
            label = row[f"{stage}_answer"]
            if label is not None:
                matrix[intended][label] += 1
        first, second = row["first_answer"], row["second_answer"]
        arm = row["strategy"]
        stats = metrics[arm]
        if first is not None:
            stats["initial"] += 1
            stats["initial_correct"] += first == intended
        if first not in {None, "unclear", intended} and second is not None:
            correct = second == intended
            stats["eligible"] += 1
            stats["recovered"] += correct
            view_stats = performance_by_view[row["view"]][arm]
            view_stats["eligible"] += 1
            view_stats["recovered"] += correct
            paired[row["run_id"]][arm].append(correct)

    differences = [mean(arms["targeted"]) - mean(arms["fixed"]) for arms in paired.values() if all(arms.values())]
    interval = None
    if len(differences) >= 2:
        rng = Random(0)
        bootstrap = sorted(mean(rng.choices(differences, k=len(differences))) for _ in range(1000))
        interval = [bootstrap[25], bootstrap[974]]
    return {"strategies": metrics, "views": performance_by_view, "confusion": confusion,
            "paired_runs": len(differences), "paired_difference": mean(differences) if differences else None,
            "paired_interval": interval, "playback_failures": sum(row["failed_stage"] is not None for row in rows)}


def evaluation_router(store: EventStore) -> APIRouter:
    router = APIRouter(prefix="/api/evaluation")
    bundled = Path(__file__).with_name("study_assets") / "manifest.json"
    packs = {"rehearsal": Pack.load(bundled, "rehearsal")}
    timing_dir = bundled.parent / "timing"
    study_manifest = os.getenv("EMORA_EVALUATION_STUDY_MANIFEST")
    study_key = os.getenv("EMORA_EVALUATION_STUDY_KEY")
    if study_key and len(study_key) < 24:
        raise RuntimeError("The evaluation operator key must be at least 24 characters.")
    if study_manifest:
        if not study_key:
            raise RuntimeError("The study requires an operator key of at least 24 characters.")
        packs["study"] = Pack.load(Path(study_manifest), "study")
    operator_header = Annotated[str | None, Header(alias="X-Emora-Study-Key")]

    def authorised_pack(mode: Mode, key: str | None, *, roster: bool = False):
        pack = packs.get(mode)
        if pack is None:
            raise HTTPException(404, "This evaluation mode is unavailable.")
        if (mode == "study" or roster) and (
            key is None or study_key is None or not compare_digest(key.encode(), study_key.encode())
        ):
            raise HTTPException(403, "Provide the study operator key.")
        if roster and len(pack.manifest.trials) != 8:
            raise HTTPException(409, "The participant roster requires an eight-trial pack.")
        return pack

    def load(db, run_id: UUID, request: Request):
        row = db.execute("""
            SELECT run.mode, run.manifest, run.result, participant.invite_digest, participant.withdrawn
            FROM evaluation_runs run LEFT JOIN evaluation_participants participant ON participant.run_id = run.run_id
            WHERE run.run_id = ?
        """, (str(run_id),)).fetchone()
        if row is None:
            raise HTTPException(404, "Evaluation run not found.")
        mode, digest, result, digest_of_invite, withdrawn = row
        if digest_of_invite is not None:
            invitation = request.cookies.get(INVITATION_COOKIE, "")
            if withdrawn or not compare_digest(invitation_digest(invitation), digest_of_invite):
                raise HTTPException(403, "Open your current participant invitation to continue.")
        pack = packs.get(mode)
        if pack is None or pack.digest != digest:
            raise HTTPException(409, "Restore this run's frozen evaluation pack before continuing.")
        return json.loads(result), pack

    def new_run(db, mode: Mode, pack: Pack, participant_code: str | None = None):
        allocation = db.execute("""
            SELECT COUNT(*) FROM evaluation_runs
            WHERE mode = ? AND manifest = ? AND (json_extract(result, '$.participant_code') IS NOT NULL) = ?
        """, (mode, pack.digest, participant_code is not None)).fetchone()[0]
        seed = randbits(32)
        run = {"id": str(uuid4()), "seed": seed, "cursor": 0,
               "trials": make_trials(pack.manifest, allocation, seed)}
        if participant_code is not None:
            run["participant_code"] = participant_code
        db.execute("INSERT INTO evaluation_runs VALUES (?, ?, ?, ?)",
                   (run["id"], mode, pack.digest, json.dumps(run)))
        return run

    def check_code(code: str):
        if code not in PARTICIPANT_CODES:
            raise HTTPException(404, "Participant code not found.")

    @router.get("/timing")
    def timing():
        return json.loads((timing_dir / "timing.json").read_text(encoding="utf-8"))

    @router.get("/timing/{variant}")
    def timing_video(variant: Literal["a", "b"]):
        return FileResponse(timing_dir / f"{variant}.webm", media_type="video/webm")

    @router.get("/status")
    def status():
        return {mode: {"version": pack.manifest.version, "trials": len(pack.manifest.trials),
                       "basis": pack.manifest.basis,
                       "roster_available": bool(study_key) and len(pack.manifest.trials) == 8}
                for mode, pack in packs.items()}

    @router.get("/participants")
    def participants(response: Response, mode: Mode = "study", key: operator_header = None):
        pack = authorised_pack(mode, key, roster=True)
        response.headers["Cache-Control"] = "no-store"
        with closing(store.connect()) as db:
            records = {code: (withdrawn, cursor) for code, withdrawn, cursor in db.execute("""
                SELECT participant.code, participant.withdrawn, json_extract(run.result, '$.cursor')
                FROM evaluation_participants participant LEFT JOIN evaluation_runs run ON participant.run_id = run.run_id
                WHERE participant.mode = ? AND participant.manifest = ?
            """, (mode, pack.digest))}
        total = len(pack.manifest.trials)
        entries = []
        for code in PARTICIPANT_CODES:
            withdrawn, cursor = records.get(code, (False, None))
            if withdrawn:
                status = "withdrawn"
            elif cursor is None:
                status = "ready" if code in records else "uninvited"
            else:
                status = "completed" if cursor == total else "in_progress"
            entries.append({"code": code, "status": status, "completed_trials": cursor or 0})
        return {"total_trials": total, "participants": entries}

    @router.post("/participants/{code}/invitation", status_code=201)
    def issue_invitation(code: str, body: InvitationIssue, response: Response,
                         mode: Mode = "study", key: operator_header = None):
        pack = authorised_pack(mode, key, roster=True)
        check_code(code)
        if mode == "study" and not body.consent_confirmed:
            raise HTTPException(422, "Confirm that approved consent was recorded before issuing a study invitation.")
        invitation = token_urlsafe(24)
        with closing(store.connect()) as db, db:
            changed = db.execute("""
                INSERT INTO evaluation_participants (mode, manifest, code, invite_digest) VALUES (?, ?, ?, ?)
                ON CONFLICT (mode, manifest, code) DO UPDATE SET invite_digest = excluded.invite_digest
                WHERE evaluation_participants.withdrawn = 0
            """, (mode, pack.digest, code, invitation_digest(invitation)))
            if not changed.rowcount:
                raise HTTPException(409, "This participant has withdrawn.")
        response.headers["Cache-Control"] = "no-store"
        return {"code": code, "invitation": invitation}

    @router.post("/participants/join")
    def join_participant(body: InvitationRedemption, request: Request, response: Response, mode: Mode = "study"):
        pack = packs.get(mode)
        if pack is None or not study_key or len(pack.manifest.trials) != 8:
            raise HTTPException(404, "Participant invitations are unavailable.")
        with closing(store.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            entry = db.execute("""
                SELECT invite_digest, run_id, withdrawn FROM evaluation_participants
                WHERE mode = ? AND manifest = ? AND code = ?
            """, (mode, pack.digest, body.code)).fetchone()
            if entry is None or entry[2] or not compare_digest(invitation_digest(body.invitation), entry[0]):
                raise HTTPException(403, "The invitation does not match this participant code. Check with the researcher.")
            if entry[1] is None:
                run = new_run(db, mode, pack, body.code)
                run_id = run["id"]
                db.execute("UPDATE evaluation_participants SET run_id = ? WHERE mode = ? AND manifest = ? AND code = ?",
                           (run_id, mode, pack.digest, body.code))
            else:
                run_id = entry[1]
        response.headers["Cache-Control"] = "no-store"
        response.set_cookie(INVITATION_COOKIE, body.invitation, httponly=True, samesite="strict",
                            secure=request.url.scheme == "https", path=f"/api/evaluation/runs/{run_id}")
        return {"id": run_id}

    @router.post("/participants/{code}/withdraw", status_code=204)
    def withdraw(code: str, mode: Mode = "study", key: operator_header = None):
        pack = authorised_pack(mode, key, roster=True)
        check_code(code)
        with closing(store.connect()) as db, db:
            changed = db.execute("UPDATE evaluation_participants SET withdrawn = 1 WHERE mode = ? AND manifest = ? AND code = ?",
                                 (mode, pack.digest, code))
            if not changed.rowcount:
                raise HTTPException(404, "This participant has no invitation.")

    @router.post("/runs", status_code=201)
    def create_run(mode: Mode = "rehearsal", key: operator_header = None):
        pack = authorised_pack(mode, key)
        with closing(store.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            run = new_run(db, mode, pack)
        return public_state(run, pack)

    @router.get("/runs/{run_id}")
    def progress(run_id: UUID, request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        with closing(store.connect()) as db:
            return public_state(*load(db, run_id, request))

    @router.post("/runs/{run_id}/responses")
    def observe(run_id: UUID, observation: Observation, request: Request):
        with closing(store.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            run, pack = load(db, run_id, request)
            record(run, pack, observation)
            db.execute("UPDATE evaluation_runs SET result = ? WHERE run_id = ?", (json.dumps(run), str(run_id)))
        return public_state(run, pack)

    @router.get("/runs/{run_id}/media/{clip_id}")
    def media(run_id: UUID, clip_id: UUID, request: Request, format: Literal["webm", "mp4"] = "webm"):
        with closing(store.connect()) as db:
            run, pack = load(db, run_id, request)
        state = public_state(run, pack)
        if state.get("media") != f"/api/evaluation/runs/{run_id}/media/{clip_id}":
            logger.warning("Rejected evaluation clip request for inactive clip: run_id=%s clip_id=%s",
                           run_id, clip_id)
            raise HTTPException(404, "Clip is unavailable for this trial.")
        if format == "mp4" and pack.manifest.purpose != "rehearsal":
            raise HTTPException(404, "Study trials use the frozen WebM media.")
        media_path = pack.directory / f"{clip_id}.{format}"
        try:
            size = media_path.stat().st_size
        except FileNotFoundError as error:
            logger.exception("Evaluation clip missing while serving: run_id=%s clip_id=%s path=%s",
                             run_id, clip_id, media_path)
            raise HTTPException(404, "Evaluation clip media file is missing.") from error
        if size == 0:
            logger.error("Evaluation clip is empty while serving: run_id=%s clip_id=%s path=%s",
                         run_id, clip_id, media_path)
            raise HTTPException(503, "Evaluation clip media file is empty.")
        logger.info("Serving evaluation clip: run_id=%s clip_id=%s path=%s size_bytes=%s",
                    run_id, clip_id, media_path, size)
        return FileResponse(media_path, media_type=f"video/{format}",
                            headers={"Cache-Control": "private, no-store"})

    @router.get("/research")
    def research(response: Response, mode: Mode = "rehearsal", format: Literal["json", "csv"] = "json",
                 roster: bool = False, key: operator_header = None):
        pack = authorised_pack(mode, key, roster=roster)
        response.headers["Cache-Control"] = "no-store"
        with closing(store.connect()) as db:
            stored = db.execute("""
                SELECT run.result FROM evaluation_runs run
                LEFT JOIN evaluation_participants participant ON participant.run_id = run.run_id
                WHERE run.mode = ? AND run.manifest = ?
                    AND (participant.run_id IS NOT NULL) = ? AND COALESCE(participant.withdrawn, 0) = 0
                ORDER BY run.rowid
            """, (mode, pack.digest, roster)).fetchall()
        runs = [json.loads(row[0]) for row in stored]
        rows = list(report_rows(runs, pack))
        if format == "json":
            expressions = {pack.manifest.clips[trial.first].expression for trial in pack.manifest.trials}
            targets = [choice for choice in pack.manifest.choices if choice in expressions]
            return {"mode": mode, "version": pack.manifest.version, "manifest_sha256": pack.digest,
                    "runs": len(runs), "completed_runs": sum(run["cursor"] == len(run["trials"]) for run in runs),
                    "summary": summarise(rows, pack.manifest.choices, targets), "trials": rows}
        output = io.StringIO()
        columns = ["run_id", "mode", "study_version", "manifest_sha256", "assignment_seed", "trial", "view", "intended",
                   "strategy", "decision", "first_clip", "first_source", "first_answer", "first_confidence",
                   "second_clip", "second_source", "second_answer", "second_confidence", "failed_stage"]
        if roster:
            columns.insert(1, "participant_code")
        writer = csv.DictWriter(output, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            # Researcher-supplied source labels can begin with a spreadsheet formula.
            protected = {key: "'" + row[key] for key in ("first_source", "second_source")
                         if row[key] and row[key].startswith(("=", "+", "-", "@"))}
            writer.writerow({**row, **protected})
        return Response(output.getvalue(), media_type="text/csv", headers={
            "Content-Disposition": 'attachment; filename="emora-emotion-evaluation.csv"',
            "Cache-Control": "no-store",
        })

    return router
