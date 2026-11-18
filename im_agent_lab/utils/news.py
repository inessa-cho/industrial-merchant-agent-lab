"""Generic news-text interpretation from visible headline and body only.

There is no episode table and no lookup of approved headlines: the reader matches general industrial
vocabulary (commodity names from the public rules plus common synonyms) and general directional language,
sentence by sentence. It is deliberately simple and often wrong; it reports its own uncertainty.
"""
import re

# Generic synonyms per public commodity id (industry vocabulary, not episode text).
SYNONYMS = {
    "memory_chips": ["memory", "dram", "hbm", "nand"],
    "logic_chips": ["chip", "chips", "processor", "semiconductor", "silicon", "foundry", "power chip"],
    "ai_accelerators": ["accelerator", "gpu", "ai chip", "compute"],
    "ai_servers": ["server", "data center", "data centre", "data-center", "cloud"],
    "laptops_pcs": ["laptop", "pc", "computer"],
    "battery_cells": ["battery", "batteries", "cell", "storage"],
    "electric_vehicles": ["electric car", "ev", "evs", "carmaker", "automaker", "vehicle"],
    "solar_panels": ["solar", "panel", "module", "photovoltaic"],
    "display_panels": ["display", "screen", "oled", "lcd"],
    "lithium": ["lithium"],
    "copper": ["copper", "wire", "cable"],
    "steel": ["steel", "mill", "stainless"],
    "crude_oil": ["oil", "crude", "barrel", "tanker", "drill", "shale"],
    "lng": ["gas", "lng"],
    "industrial_robots": ["robot arm", "industrial robot", "automation", "robots"],
    "tungsten_antimony": ["tungsten", "antimony", "minor metal"],
    "rare_earth_magnets": ["magnet", "rare earth", "rare-earth"],
    "nickel": ["nickel"],
    "wind_turbines": ["wind", "turbine"],
    "coal": ["coal"],
    "humanoid_robots": ["humanoid"],
    "chipmaking_equipment": ["lithography", "chip tool", "chipmaking", "fab tool"],
    "power_transformers": ["transformer", "grid equipment", "electrical gear"],
    "construction_machinery": ["excavator", "digger", "construction machine", "bulldozer"],
}
UP = ["surge", "soar", "jump", "record", "high", "rise", "rising", "rose", "climb", "boom", "demand", "shortage", "tight",
      "sold out", "reserved", "pricier", "more expensive", "spike", "rally", "hoard", "attack", "halt", "pause", "curb",
      "ban", "squeeze", "scarce", "wait", "backlog", "order", "invest", "expand", "build", "raise prices", "cheered"]
DOWN = ["slump", "slide", "drop", "fall", "fell", "plunge", "low", "glut", "surplus", "oversupply", "cheap", "price war",
        "cut price", "discount", "cool", "cooled", "weak", "slow", "cancel", "delay", "shutter", "closed", "idle",
        "flood", "decline", "shrink", "trim", "less", "fewer", "lower"]


def _rx(words):
    return re.compile(r"\b(" + "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True)) + r")\b", re.I)


_UP, _DOWN = _rx(UP), _rx(DOWN)


class NewsReader:
    def __init__(self, public, headline_weight=2.0, category_spillover=0.3):
        self.headline_weight = headline_weight
        self.spill = category_spillover
        self.category = {c["id"]: c["category"] for c in public["commodities"]}
        self.terms = {}
        for c in public["commodities"]:
            words = set(SYNONYMS.get(c["id"], [])) | {c["name"].lower()}
            self.terms[c["id"]] = _rx(words)

    def analyze(self, news):
        """{commodity: {"score": signed float, "confidence": 0..1}} inferred from the visible text."""
        if not news:
            return {}
        parts = [(news["headline"], self.headline_weight)] + [(line, 1.0) for line in news["body"]]
        raw = {}
        for text, w in parts:
            for sentence in re.split(r"(?<=[.;!?])\s+", text):
                d = len(_UP.findall(sentence)) - len(_DOWN.findall(sentence))
                if d == 0:
                    continue
                for cid, rx in self.terms.items():
                    if rx.search(sentence):
                        raw[cid] = raw.get(cid, 0.0) + w * (1 if d > 0 else -1) * min(abs(d), 2)
        out = {cid: s for cid, s in raw.items()}
        for cid, s in raw.items():                     # weak spillover to the same public category
            for other, cat in self.category.items():
                if other != cid and cat == self.category[cid] and other not in raw:
                    out[other] = out.get(other, 0.0) + self.spill * s
        return {cid: {"score": s, "confidence": min(1.0, abs(s) / 4.0)} for cid, s in out.items() if abs(s) > 1e-9}
