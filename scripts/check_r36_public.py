#!/usr/bin/env python3
"""Fail-closed validation of an approved r36/r37/r41/r42/r44 public snapshot.

The private workbook is never checked into Git. Its verified SHA256 is pinned
in a versioned public manifest. The historic r35 facts log is read only as
a measurement-preservation baseline, never as a public fallback.
"""
from __future__ import annotations
import argparse, hashlib, json, re, sys
from collections import Counter
from pathlib import Path

def data(path: Path, prefix: str) -> dict:
    raw = path.read_text(encoding="utf-8").strip()
    if not raw.startswith(prefix) or not raw.endswith(";"):
        raise ValueError("Invalid JSONP payload " + path.name)
    return json.loads(raw[len(prefix):-1])

def require(ok, label):
    if not ok:
        raise ValueError(label)

def manifest_profile(pinned: dict) -> dict:
    revision = pinned.get("revision")
    require(revision in ("2026-10-25-r36", "2026-11-01-r37", "2026-11-16-r41", "2026-11-17-r42", "2026-12-03-r44", "2026-12-08-r47"), "unsupported manifest revision")
    # Only the already-published r36 manifest may omit these historical fields.
    legacy = {"schema_version": "1.2", "app_version": "0.20", "model_version": "r36",
              "decision_date": "2026-10-25"} if revision == "2026-10-25-r36" else {}
    profile = {}
    for key in ("schema_version", "app_version", "model_version", "decision_date"):
        value = pinned.get(key, legacy.get(key))
        require(isinstance(value, str) and bool(value.strip()), "manifest missing " + key)
        profile[key] = value
    if revision in ("2026-11-01-r37", "2026-11-16-r41", "2026-11-17-r42", "2026-12-03-r44", "2026-12-08-r47"):
        for key in ("seed_model_version", "game_data_version"):
            value = pinned.get(key)
            require(isinstance(value, str) and bool(value.strip()), "manifest missing " + key)
            profile[key] = value
    return profile

def verify_r47(d: dict, pinned: dict, facts: Path) -> dict:
    """r47 guard: preserve historic PR while accepting 120 new same-method measurements."""
    individuals=d["individuals"]; roles=d["roles"]; coverage=d["coverageMatrix"]
    active={x["id"] for x in individuals}
    inactive=set(d["inactiveIndividualIds"])
    require(len(individuals)==pinned["individuals"]==51 and len(active)==51, "r47 individuals/duplicates")
    require(len(inactive)==pinned["inactive"]==12 and not (active&inactive),"r47 inactive mismatch")
    require(len(roles)==pinned["roles"]==33 and len({x["id"] for x in roles})==33,"r47 roles")
    require(len(coverage)==pinned["coverage"]==47,"r47 coverage")
    require(len(d["speciesAssessments"])==pinned["assessments"]==63,"r47 species tier")
    require(len(d["speciesMaster"])==pinned["species_count"]==113,"r47 species facts")
    require(d["meta"]["sourceMeasurementCount"]==pinned["source_measurements"]==339,"r47 measurements")
    require(sum(p["primaryPR"] is not None for p in individuals)==pinned["active_pr"]==46,"r47 primary PR")
    require(sum(len(p["measurements"]) for p in individuals)==pinned["active_measurement_rows"]==279,"r47 active PR history")
    require(sum(x["domain"]=="食材" and x.get("phase6FoodClass") and x.get("cookingEvidence")=="P6_R23_PROVISIONAL" for x in coverage)==19,"r47 Phase6")
    for r in roles:
        require(r.get("incumbent") in active | {None} and r.get("backup") in active | {None},"r47 archived role occupant")
        for c in r.get("targetCandidates",[]):
            require("status" in c and "confidence" in c,"r47 candidate provenance")
    for c in coverage:
        for value in (c.get("holder"),c.get("backup")):
            require(all(i in active for i in re.findall(r"IND-\\d{4}",str(value or ""))),"r47 coverage archived ref")
    for x in individuals:
        pr=x.get("primaryPR")
        if pr is None:
            require(x.get("topPercent") is None,"r47 unmeasured PR may not be 0")
        else:
            require(x.get("primaryEvalLv")==30 and any(m.get("lv")==30 and m.get("metric")==x.get("primaryMetric") and m.get("pr")==pr for m in x.get("measurements",[])),"r47 primary PR provenance "+x["id"])
        require(x.get("quality") is None or isinstance(x.get("quality"),str),"r47 quality status")
        require(x.get("currentDecisionStatus") in ("active","provisional","confirmed_keep_shiny","confirmed_keep_provisional"),"r47 decision provenance")
    by={x["id"]:x for x in individuals}
    require(by["IND-0055"]["level"]==19 and "帰還" in str(by["IND-0055"].get("investmentWindow","")),"r47 Doduo return")
    require(by["IND-0062"]["shiny"] is True and "色違い" in by["IND-0062"]["disposition"],"r47 shiny protection")
    require(by["IND-0063"]["currentSpeciesKey"]=="quaxly" and any(s["key"]=="quaxly" for s in d["speciesMaster"]),"r47 Quaxly species")
    for iid in ("IND-0042","IND-0053","IND-0058","IND-0062","IND-0063"):
        require(by[iid]["primaryPR"] is None,"r47 unknown PR "+iid)
    for key,value in (("doduo_candy",224),("pumpkaboo_candy",64),("houndour_candy",118),("cutiefly_candy",39),("diglett_candy",120),("happiny_candy",69),("universal_candy_s",108),("universal_candy_m",21),("universal_candy_l",0),("dream_shard",890000)):
        require(d["resources"][key]["value"]==value and d["resources"][key]["observedAt"]=="2026-12-08","r47 resource "+key)
    require(d["resources"]["main_skill_seed"]["value"]==10 and d["resources"]["main_skill_seed"]["observedAt"]=="2026-12-01","r47 dated main seed")
    prior=data(facts,"window.APP_CURRENT_FACTS=")
    historic={x["id"]:x for x in prior["individuals"]}
    require(set(historic)-active=={"IND-0027","IND-0021","IND-0026","IND-0037"},"r47 historic retirement mismatch")
    for iid,old in historic.items():
        if iid not in active:continue
        current=by[iid]
        a=Counter((m["lv"],m["metric"],m["pr"]) for m in old["measurements"])
        b=Counter((m["lv"],m["metric"],m["pr"]) for m in current["measurements"])
        require(not (a-b),"r47 historical measurements changed "+iid)
    return {"status":"PASS","revision":d["meta"]["revision"],"counts":{"individuals":51,"primary_pr":46,"roles":33,"coverage":47,"species_tiers":63,"history_rows":279}}

def verify(candidate: Path, manifest: Path, facts: Path):
    pinned=json.loads(manifest.read_text(encoding="utf-8"))
    profile=manifest_profile(pinned)
    raw=candidate.read_bytes()
    sha=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\x00"+raw).hexdigest()
    require(sha==pinned["data_blob_sha"],"Data blob differs from audited snapshot")
    d=data(candidate,"window.APP_DATA=")
    m=d["meta"]
    require(m["revision"]==pinned["revision"],"revision mismatch")
    require(m["sourceSha256"]==pinned["source_sha256"],"source provenance mismatch")
    require(m["schemaVersion"]==profile["schema_version"] and m["modelVersion"]==profile["model_version"],"schema/model mismatch")
    require(m["appVersion"]==profile["app_version"],"app version mismatch")
    if "seed_model_version" in profile:
        require(m.get("seedModelVersion")==profile["seed_model_version"],"seed model mismatch")
        require(m.get("gameDataVersion")==profile["game_data_version"],"game data version mismatch")
    require(all(m.get(key)==m["revision"] for key in
                ("currentFactsRevision","currentDecisionRevision","currentAssignmentsRevision")),
            "mixed current revisions")
    i=d["individuals"]; r=d["roles"]; c=d["coverageMatrix"]; a=d["speciesAssessments"]
    inactive=set(d["inactiveIndividualIds"]); ids=[x["id"] for x in i]
    if m["revision"]=="2026-12-08-r47":
        return verify_r47(d, pinned, facts)
    expected_live=49 if m["revision"]=="2026-12-03-r44" else (43 if m["revision"]=="2026-11-17-r42" else (45 if m["revision"]=="2026-11-16-r41" else 35))
    expected_inactive=12 if m["revision"] in ("2026-11-17-r42","2026-12-03-r44") else (9 if m["revision"]=="2026-11-16-r41" else 8)
    expected_pr=26 if m["revision"] in ("2026-11-17-r42","2026-12-03-r44") else (29 if m["revision"]=="2026-11-16-r41" else 30)
    require(len(i)==pinned["individuals"]==expected_live and len(set(ids))==expected_live,"individual count/duplicates")
    require(len(inactive)==pinned["inactive"]==expected_inactive and not (inactive&set(ids)),"retired present")
    require(sum(x["primaryPR"] is not None for x in i)==pinned["active_pr"]==expected_pr,"PR count")
    require(len(r)==pinned["roles"]==33 and len({x["id"] for x in r})==33,"RoleSlot count")
    require(len(c)==pinned["coverage"]==47 and len({x["id"] for x in c})==47,"Coverage count")
    require(len(a)==pinned["assessments"]==63 and len({x["id"] for x in a})==63,"Tier count")
    require(len(d.get("speciesMaster",[]))==(112 if m["revision"]=="2026-12-03-r44" else (108 if m["revision"] in ("2026-11-16-r41","2026-11-17-r42") else 98)),"species count")
    require(m["sourceMeasurementCount"]==pinned["source_measurements"]==219,"source measurements")
    require(all((x.get("currentDecisionDate") or "")>=profile["decision_date"] for x in i),"stale individual judgment")
    require(all(x.get("currentDecisionStatus") in ("active","provisional") for x in i),"decision status")
    require(all(x.get("investmentWindow") for x in i),"investment evaluation missing")
    require(all(x.get("roleFit") and x.get("cookingContribution") for x in i),"evaluation axes missing")
    require(all("status" in x and "confidence" in x for x in a),"tier provenance missing")
    require(sum(x["domain"]=="食材" and x.get("phase6FoodClass") and
                x.get("cookingEvidence")=="P6_R23_PROVISIONAL" for x in c)==19,
            "Phase6 19 food classification missing/provisional status")
    for x in r:
        for k in ("incumbent","backup"):
            require(not x.get(k) or x[k] in ids,"retired RoleSlot reference "+x["id"])
        require(x.get("cookingDemand") and x.get("investmentGate"),"role gates missing")
        for cand in x.get("targetCandidates",[]):
            require("status" in cand and "confidence" in cand,"candidate confidence/status missing")
    for x in c:
        for val in (x.get("holder"),x.get("backup")):
            require(all(v in ids for v in re.findall(r"IND-\d{4}",str(val or ""))),
                    "retired coverage reference "+x["id"])
    for x in i:
        require(bool(x.get("currentSpeciesKey")),"current species identity missing "+x["id"])
        if x["primaryPR"] is None:
            require(x.get("topPercent") is None,"unmeasured PR displayed as 0")
        if x.get("quality") is None:
            require(x.get("qualityStatus")=="unmeasured","unrated individual status")
    for iid in (["IND-0030","IND-0032","IND-0041","IND-0042","IND-0043"]+
                (["IND-%04d"%j for j in range(44,62 if m["revision"]=="2026-12-03-r44" else (56 if m["revision"]=="2026-11-17-r42" else 55))] if m["revision"] in ("2026-11-16-r41","2026-11-17-r42","2026-12-03-r44") else [])):
        x=next(y for y in i if y["id"]==iid)
        require(x["primaryPR"] is None,"known unmeasured PR "+iid)
    tiers={(x["speciesKey"],x["roleKey"]):x for x in a}
    for species, role in (("blastoise","milk_specialist"),("raichu","berry_electric")):
        a0=tiers[(species,role)]
        require(a0["grade"]=="S" and a0["status"]=="provisional","provisional S mislabeled")
    require(next(x for x in r if x["id"]=="ROLE-019")["backup"]=="IND-0041","corn backup")
    require(next(x for x in r if x["id"]=="ROLE-018")["priority"]=="高","oil priority")
    require(next(x for x in r if x["id"]=="ROLE-029")["priority"]=="中","avocado priority")
    prior=data(facts,"window.APP_CURRENT_FACTS=")
    by_id={x["id"]:x for x in prior["individuals"]}
    new_ids=set(ids)-set(by_id)
    retired_old=set(by_id)-set(ids)
    if m["revision"] in ("2026-11-16-r41","2026-11-17-r42","2026-12-03-r44"):
        require(new_ids=={"IND-%04d"%j for j in range(44,62 if m["revision"]=="2026-12-03-r44" else (56 if m["revision"]=="2026-11-17-r42" else 55))}, "unexpected newly active IDs")
        require(retired_old==({"IND-0027","IND-0021","IND-0026","IND-0037"} if m["revision"] in ("2026-11-17-r42","2026-12-03-r44") else {"IND-0027"}), "old measured individual not archived as expected")
        require("IND-0027" in inactive, "retired measured individual absent from archive")
        dar=next(x for x in i if x["id"]=="IND-0053")
        require(dar["primaryPR"] is None and dar["mainSkill"].startswith("ナイトメア"), "Darkrai special PR must remain unmeasured")
        require(next(x for x in i if x["id"]=="IND-0054")["primaryPR"] is None, "new Stufful invented PR")
    else:
        require(not new_ids and not retired_old, "historical/current active IDs differ")
    def row_signature(xs):
        return Counter((m["lv"],m["metric"],m["pr"]) for m in xs)
    for x in i:
        old=by_id.get(x["id"])
        if old is None:
            require(x["primaryPR"] is None and not x["measurements"], "unmeasured new individual has fabricated PR "+x["id"])
            continue
        require(x["primaryPR"]==old["primaryPR"],"primary PR changed "+x["id"])
        require(row_signature(x["measurements"])==row_signature(old["measurements"]),
                "Measurement history lost "+x["id"])
    return {"status":"PASS","revision":m["revision"],"counts":{ "individuals":len(i),
      "primary_pr":sum(x["primaryPR"] is not None for x in i), "roles":len(r),
      "coverage":len(c),"species_tiers":len(a), "history_rows":sum(len(x["measurements"]) for x in i)}}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--candidate",required=True,type=Path)
    p.add_argument("--manifest",required=True,type=Path)
    p.add_argument("--facts",required=True,type=Path)
    a=p.parse_args()
    try:
        print(json.dumps(verify(a.candidate,a.manifest,a.facts),ensure_ascii=False))
    except Exception as e:
        print("BLOCKED:",str(e),file=sys.stderr)
        return 2
    return 0
if __name__=="__main__":
    sys.exit(main())
