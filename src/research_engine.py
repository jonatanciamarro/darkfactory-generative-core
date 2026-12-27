"""DarkFactory Research Engine (Wikipedia Ground-Truth Extractor).

Extracts verifiable historical facts, proper nouns, timelines, dramatic hooks,
and visual opportunities from Wikipedia REST APIs to ground documentary scripts
in verified truth and eliminate AI hallucinations/reused slop.
"""

import argparse
import json
import logging
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger("ResearchEngine")
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
SCRIPTS_DIR = DATA_DIR / "scripts"
try:
    from src.video.public_domain_research import PublicDomainResearchEngine
except ImportError:
    try:
        from video.public_domain_research import PublicDomainResearchEngine  # type: ignore[no-redef]
    except ImportError:
        PublicDomainResearchEngine = None  # type: ignore[assignment,misc]
USER_AGENT = (
    "DarkFactoryBot/1.0 (contact@darkfactory.ai; https://darkfactory.ai) Python-urllib"
)


@dataclass
class ResearchFact:
    statement: str
    category: str
    source_title: str
    source_url: str


@dataclass
class ResearchReport:
    topic: str
    query: str
    summary: str
    page_title: str
    page_url: str
    key_figures: list[str] = field(default_factory=list)
    key_locations: list[str] = field(default_factory=list)
    numerical_facts: list[str] = field(default_factory=list)
    timeline: list[dict[str, str]] = field(default_factory=list)
    dramatic_hooks: list[str] = field(default_factory=list)
    visual_opportunities: list[str] = field(default_factory=list)
    verified_facts: list[dict[str, Any]] = field(default_factory=list)
    related_topics: list[dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class WikipediaResearcher:
    """Ground-Truth Historical and Scientific Researcher using Wikipedia APIs."""

    def __init__(
        self, user_agent: str = USER_AGENT, max_retries: int = 3, timeout: int = 15
    ) -> None:
        self.user_agent = user_agent
        self.max_retries = max_retries
        self.timeout = timeout

    def _http_get_json(self, url: str) -> dict[str, Any] | None:
        """HTTP GET request with automatic retry, exponential backoff, and JSON parsing."""
        req = urllib.request.Request(
            url, headers={"User-Agent": self.user_agent, "Accept": "application/json"}
        )
        for attempt in range(1, self.max_retries + 1):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    if resp.status == 200:
                        raw = resp.read().decode("utf-8")
                        return json.loads(raw)
            except urllib.error.HTTPError as e:
                if e.code in (403, 404):
                    logger.debug(f"HTTP {e.code} for URL: {url} (skipping)")
                    return None
                logger.warning(
                    f"HTTP {e.code} for URL: {url} (attempt {attempt}/{self.max_retries})"
                )
                time.sleep(1.0 * attempt)
            except Exception as e:  # noqa: BLE001
                logger.warning(
                    f"Request error for URL {url}: {e} (attempt {attempt}/{self.max_retries})"
                )
                time.sleep(1.0 * attempt)
        return None

    def search_articles(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        """Search Wikipedia for matching articles using the action API."""
        encoded_query = urllib.parse.quote(query)
        url = f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={encoded_query}&srlimit={limit}&format=json"
        data = self._http_get_json(url)
        if not data or "query" not in data or "search" not in data["query"]:
            return []
        results = []
        for item in data["query"]["search"]:
            results.append(
                {
                    "title": item.get("title", ""),
                    "page_id": item.get("pageid", 0),
                    "snippet": re.sub("<[^>]+>", "", item.get("snippet", "")),
                    "wordcount": item.get("wordcount", 0),
                }
            )
        return results

    def get_page_summary(self, title: str) -> dict[str, Any] | None:
        """Retrieve REST API v1 summary for a given Wikipedia title."""
        safe_title = urllib.parse.quote(title.replace(" ", "_"))
        url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{safe_title}"
        return self._http_get_json(url)

    def get_related_pages(self, title: str) -> list[dict[str, str]]:
        """Retrieve related pages for additional context."""
        safe_title = urllib.parse.quote(title.replace(" ", "_"))
        url = f"https://en.wikipedia.org/api/rest_v1/page/related/{safe_title}"
        data = self._http_get_json(url)
        if not data or "pages" not in data:
            return []
        related = []
        for p in data["pages"][:6]:
            related.append(
                {
                    "title": p.get("title", ""),
                    "description": p.get("description", ""),
                    "extract": p.get("extract", ""),
                }
            )
        return related

    def extract_numerical_facts(self, text: str) -> list[str]:
        """Extract quantitative facts (dates, times, numbers, measurements)."""
        patterns = [
            "\\b(?:\\d{1,2}:\\d{2}(?:\\s*(?:AM|PM|am|pm|MSK|UTC))?)\\b",
            "\\b(?:(?:January|February|March|April|May|June|July|August|September|October|November|December)\\s+\\d{1,2},\\s+\\d{4})\\b",
            "\\b(?:\\d{1,2}\\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\\s+\\d{4})\\b",
            "\\b(?:19\\d{2}|20\\d{2})\\b",
            "\\b(?:\\d+(?:[.,]\\d+)?\\s*(?:million|billion|thousand|hundred|warheads|missiles|seconds|minutes|hours|kilometres|km|miles|tons|megatons))\\b",
        ]
        found = set()
        for p in patterns:
            for match in re.finditer(p, text, re.IGNORECASE):
                snippet_start = max(0, match.start() - 30)
                snippet_end = min(len(text), match.end() + 30)
                context = text[snippet_start:snippet_end].strip()
                found.add(context)
        return sorted(found)[:10]

    def extract_key_figures_and_places(self, text: str) -> tuple[list[str], list[str]]:
        """Identify proper nouns representing figures, organizations, and military locations."""
        figure_patterns = [
            "\\b(?:Lieutenant\\s+Colonel|Colonel|General|President|Officer|Secretary)\\s+[A-Z][a-z]+(?:\\s+[A-Z][a-z]+)*\\b",
            "\\b(?:Stanislav\\s+Petrov|Yury\\s+Votintsev|Yuri\\s+Andropov|Ronald\\s+Reagan)\\b",
        ]
        location_patterns = [
            "\\b(?:Serpukhov-15|Moscow|Kremlin|Oko|Molniya|NORAD|Omaha|Bunker|White\\s+House)\\b",
            "\\b[A-Z][a-z]+(?:\\s+[A-Z][a-z]+)*\\s+(?:Bunker|Base|Station|Headquarters|Facility|Complex)\\b",
        ]
        figures = set()
        locations = set()
        for pat in figure_patterns:
            for m in re.finditer(pat, text):
                figures.add(m.group(0))
        for pat in location_patterns:
            for m in re.finditer(pat, text):
                locations.add(m.group(0))
        return (sorted(figures), sorted(locations))

    def synthesize_dramatic_hooks(self, summary: str, facts: list[str]) -> list[str]:
        """Synthesize high-tension psychological and existential narrative angles."""
        hooks = []
        if any(
            
                "nuclear" in f.lower() or "warhead" in f.lower()
                for f in facts + [summary]
            
        ):
            hooks.append(
                "Existential Threat: A hair-trigger alert that brought civilization within minutes of full thermonuclear exchange."
            )
        if any(
            
                "minutes" in f.lower() or "protocol" in f.lower()
                for f in facts + [summary]
            
        ):
            hooks.append(
                "Ticking Clock Dilemma: The officer had only a narrow window of minutes to decide whether to launch retaliatory strikes."
            )
        if any(
            
                "false" in f.lower()
                or "glitch" in f.lower()
                or "cloud" in f.lower()
                or ("satellite" in f.lower())
                for f in facts + [summary]
            
        ):
            hooks.append(
                "The Machine Error: Early-warning satellites mistook high-altitude sun reflections on clouds for intercontinental ballistic missile plumes."
            )
        if any(
            
                "hunch" in f.lower()
                or "gut" in f.lower()
                or "trust" in f.lower()
                or ("protocol" in f.lower())
                for f in facts + [summary]
            
        ):
            hooks.append(
                "Human Disobedience: Protocol demanded immediate authorization, but one man broke Soviet military doctrine by trusting human intuition."
            )
        if not hooks:
            hooks.append(
                "Unseen Crossroads: A classified historical turning point where an individual decision quietly altered world history."
            )
        return hooks

    def synthesize_visual_opportunities(
        self, title: str, summary: str, locations: list[str]
    ) -> list[str]:
        """Suggest concrete, cinematic visual B-Roll prompts for generation."""
        opportunities = [
            f"Establishing Wide: Low-light exterior of top-secret Cold War installation ({(', '.join(locations) if locations else 'Military Facility')}), misty 1980s atmospheric fog, security watchtowers, harsh floodlights.",
            "Console Macro: Phosphor-green CRT monitor terminal displaying rising telemetry curves, flashing Cyrillic status indicators, analog rotary dials.",
            "Human Psychological Portrait: Sweating commanding officer in authentic 1980s Soviet military uniform, chiaroscuro lighting, tense expression hovering over encrypted communications.",
            "Industrial Hardware Close-Up: Heavy mechanical warning beacons rotating behind wire-mesh cages, red pulsing strobe reflection across brushed aluminum consoles.",
            "Orbital / Macro Abstract: Stylized early satellite sensor lens capturing high-altitude cloud tops, lens flare masking critical telemetry data.",
        ]
        return opportunities

    def research_topic(self, topic: str) -> ResearchReport:
        """Run complete factual investigation on a topic and return a ResearchReport."""
        logger.info(f"Researching topic: '{topic}' via Wikipedia REST APIs...")
        search_results = self.search_articles(topic, limit=5)
        if not search_results:
            logger.warning(f"No Wikipedia articles found directly for query: {topic}")
            target_title = topic
            page_summary = None
        else:
            target_title = search_results[0]["title"]
            logger.info(f"Top matching article: '{target_title}'")
            page_summary = self.get_page_summary(target_title)
        if not page_summary:
            page_summary = self.get_page_summary(topic) or {}
        if (
            not page_summary or not page_summary.get("extract")
        ) and PublicDomainResearchEngine is not None:
            try:
                pd_engine = PublicDomainResearchEngine()
                dossier = pd_engine.build_dossier(topic)
                if dossier and dossier.facts:
                    combined_statements = " ".join(f.statement for f in dossier.facts)
                    page_summary = {
                        "title": dossier.topic,
                        "extract": combined_statements,
                        "description": f"Public Domain Dossier for {dossier.topic}",
                        "content_urls": {
                            "desktop": {
                                "page": dossier.facts[0].url if dossier.facts else ""
                            }
                        },
                    }
                    target_title = dossier.topic
                    logger.info(
                        f"Retrieved {len(dossier.facts)} facts via PublicDomainResearchEngine fallback."
                    )
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"PublicDomainResearchEngine fallback failed: {exc}")
        extract = page_summary.get("extract", "")
        page_summary.get("description", "")
        page_url = (
            page_summary.get("content_urls", {}).get("desktop", {}).get("page", "")
            or f"https://en.wikipedia.org/wiki/{urllib.parse.quote(target_title.replace(' ', '_'))}"
        )
        related_pages = self.get_related_pages(target_title)
        full_corpus = f"{extract} " + " ".join(
            r.get("extract", "") for r in related_pages
        )
        numbers = self.extract_numerical_facts(full_corpus)
        figures, locations = self.extract_key_figures_and_places(full_corpus)
        dramatic_hooks = self.synthesize_dramatic_hooks(extract, numbers)
        visual_opps = self.synthesize_visual_opportunities(
            target_title, extract, locations
        )
        verified_facts = []
        if extract:
            sentences = re.split("(?<=[.!?])\\s+", extract)
            for s in sentences:
                s_clean = s.strip()
                if len(s_clean) > 20:
                    verified_facts.append(
                        {"statement": s_clean, "source": target_title, "url": page_url}
                    )
        timeline = []
        for num in numbers:
            if re.search("\\b(?:19\\d{2}|20\\d{2}|September|October|AM|PM)\\b", num):
                timeline.append({"context": num})
        report = ResearchReport(
            topic=topic,
            query=topic,
            summary=extract,
            page_title=target_title,
            page_url=page_url,
            key_figures=figures,
            key_locations=locations,
            numerical_facts=numbers,
            timeline=timeline[:6],
            dramatic_hooks=dramatic_hooks,
            visual_opportunities=visual_opps,
            verified_facts=verified_facts[:8],
            related_topics=related_pages,
        )
        return report

    @staticmethod
    def _annotate_scenes_with_facts(script_data: dict[str, Any], research: ResearchReport) -> None:
        """Annotates scenes with fact-check notes matching verified facts (slice 12 extraction)."""
        scenes = script_data.get("scenes", [])
        for scene in scenes:
            scene_text = scene.get("audio_text", "").lower()
            scene_facts = []
            for fact in research.verified_facts:
                words = [
                    w
                    for w in re.findall("\\w+", fact["statement"].lower())
                    if len(w) > 4
                ]
                if any(w in scene_text for w in words):
                    scene_facts.append(fact["statement"])
            if scene_facts:
                scene["fact_check_notes"] = scene_facts[:2]

    def enrich_script(
        self,
        script_path: Path,
        research: ResearchReport,
        output_path: Path | None = None,
    ) -> dict[str, Any]:
        """Enriches an existing script JSON with factual ground-truth research metadata."""
        with open(script_path, "r", encoding="utf-8") as f:
            script_data = json.load(f)
        script_data["factual_ground_truth"] = {
            "source_topic": research.topic,
            "wikipedia_title": research.page_title,
            "wikipedia_url": research.page_url,
            "key_figures": research.key_figures,
            "key_locations": research.key_locations,
            "verified_numerical_facts": research.numerical_facts,
            "dramatic_hooks": research.dramatic_hooks,
            "visual_opportunities": research.visual_opportunities,
        }
        if PublicDomainResearchEngine is not None:
            try:
                pd_engine = PublicDomainResearchEngine()
                dossier = pd_engine.build_dossier(research.topic)
                if dossier and dossier.media_assets:
                    script_data["factual_ground_truth"]["public_domain_media"] = [
                        asdict(m) if hasattr(m, "__dataclass_fields__") else m
                        for m in dossier.media_assets
                    ]
            except Exception as _exc_imp24:  # noqa: BLE001
                logger.debug("Suppressed exception (%s): %s", type(_exc_imp24).__name__, _exc_imp24)
        self._annotate_scenes_with_facts(script_data, research)
        target_out = output_path or script_path
        tmp_path = target_out.with_suffix(f".tmp.{os.getpid()}")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(script_data, f, indent=2, ensure_ascii=False)
        tmp_path.replace(target_out)
        logger.info(f"Enriched script saved atomically to: {target_out}")
        return script_data


def main() -> None:
    parser = argparse.ArgumentParser(
        description="DarkFactory Wikipedia Research Engine"
    )
    parser.add_argument(
        "--topic",
        type=str,
        default="1983 Soviet nuclear false alarm incident",
        help="Topic to research on Wikipedia",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=str(SCRIPTS_DIR / "research_soviet_glitch.json"),
        help="Destination JSON file for research report",
    )
    parser.add_argument(
        "--enrich-script",
        type=str,
        default=None,
        help="Optional script path to enrich with research data",
    )
    args = parser.parse_args()
    researcher = WikipediaResearcher()
    report = researcher.research_topic(args.topic)
    out_file = Path(args.output)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    tmp_file = out_file.with_suffix(f".tmp.{os.getpid()}")
    with open(tmp_file, "w", encoding="utf-8") as f:
        json.dump(report.to_dict(), f, indent=2, ensure_ascii=False)
    tmp_file.replace(out_file)
    try:
        slug = re.sub("[^\\w]", "_", report.page_title).lower()[:40].strip("_")
        if not slug:
            slug = "dossier_latest"
        dossier_dir = DATA_DIR / "processed" / "research_dossiers"
        dossier_dir.mkdir(parents=True, exist_ok=True)
        dossier_file = dossier_dir / f"{slug}.json"
        tmp_dossier = dossier_file.with_suffix(f".tmp.{os.getpid()}")
        with open(tmp_dossier, "w", encoding="utf-8") as df:
            json.dump(report.to_dict(), df, indent=2, ensure_ascii=False)
        tmp_dossier.replace(dossier_file)
        logger.info(f"Research dossier archived to: {dossier_file}")
    except Exception as ex:  # noqa: BLE001
        logger.warning(f"Could not mirror dossier to processed directory: {ex}")
    print("\n=======================================================")
    print("🔬 DARKFACTORY RESEARCH REPORT COMPLETED")
    print("=======================================================")
    print(f"Topic: {report.topic}")
    print(f"Article: {report.page_title} ({report.page_url})")
    print(f"Summary: {report.summary[:180]}...")
    print(
        f"Key Figures: {(', '.join(report.key_figures) if report.key_figures else 'None detected')}"
    )
    print(
        f"Key Locations: {(', '.join(report.key_locations) if report.key_locations else 'None detected')}"
    )
    print(f"Dramatic Hooks ({len(report.dramatic_hooks)}):")
    for h in report.dramatic_hooks:
        print(f"  • {h}")
    print(f"Visual Opportunities ({len(report.visual_opportunities)}):")
    for v in report.visual_opportunities:
        print(f"  • {v}")
    print(f"\nReport written atomically to: {out_file}")
    if args.enrich_script:
        script_file = Path(args.enrich_script)
        if script_file.exists():
            researcher.enrich_script(script_file, report)


if __name__ == "__main__":
    main()
