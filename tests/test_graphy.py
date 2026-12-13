"""Offline tests: no model, no downloads (the bag-of-words embedder stands in)."""
import json
from pathlib import Path

import pytest

from graphy import graphrag
from graphy.app import App
from graphy.extract import ExtractionReport, apply_extraction, score
from graphy.kg import KnowledgeGraph
from graphy.llm import ScriptedLLM

DATA = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    import os
    os.environ["GRAPHY_EMBEDDER"] = "bow"
    return App(data=DATA, var=tmp_path_factory.mktemp("var"))


# --- taxonomy ----------------------------------------------------------------
def test_taxonomy_paths_and_is_a(app):
    t = app.taxonomy
    assert t.path("single-origin") == "All Products > Coffee > Whole Bean Coffee > Single-Origin Coffee"
    assert t.is_a("cold-brew", "ready-to-drink")
    assert not t.is_a("cold-brew", "coffee")
    assert {c.id for c in t.descendants("coffee")} == {"whole-bean", "single-origin", "blend", "ground"}


def test_taxonomy_synonyms_and_plurals(app):
    t = app.taxonomy
    assert t.get("RTD").id == "ready-to-drink"
    found = [c.id for c in t.find_mentions("any canned drinks or whole bean coffees?")]
    assert found == ["ready-to-drink", "whole-bean"]


def test_taxonomy_exports_skos(app):
    ttl = app.taxonomy.to_skos().serialize(format="turtle")
    assert "skos:broader" in ttl and "skos:altLabel" in ttl


# --- ontology ----------------------------------------------------------------
def test_ontology_domain_and_range(app):
    o = app.ontology
    assert o.check("CoffeeFarm", "supplies", "GreenCoffeeLot") == []  # subclasses count
    assert o.check("Store", "supplies", "Product")  # a store is not a supplier
    assert o.check("Product", "flavouredWith", "Ingredient") == ["unknown relation 'flavouredWith'"]


def test_ontology_rules_become_owl_property_chains(app):
    o = app.ontology
    chains = {r.name: o.rule_as_chain(r) for r in o.rules}
    assert chains["incident-reaches-users"] == ["affects", "usedIn"]
    ttl = o.to_owl().serialize(format="turtle")
    assert "owl:propertyChainAxiom" in ttl and "owl:TransitiveProperty" in ttl


def test_gold_graph_fits_ontology(app):
    kg = KnowledgeGraph.from_gold(DATA / "gold.yaml", app.taxonomy)
    assert kg.validate(app.ontology) == []


# --- inference ---------------------------------------------------------------
def test_inference_propagates_incidents_through_recipes(app):
    kg = app.build_gold()
    affected = {kg.name(f.o) for f in kg.facts.values()
                if f.s == "inc-2026-09" and f.r == "affects" and kg.entities[f.o].type == "Product"}
    assert affected == {"Huila Sunrise", "Morning Harbor Blend", "Morning Harbor Ground", "Hazelnut Oat Latte"}


def test_inference_is_explained_down_to_documents(app):
    kg = app.build_gold()
    proof = kg.explain(("inc-2026-09", "affects", "hazelnut-oat-latte"))
    assert proof[0].endswith("(rule: incident-reaches-users)")
    assert any("[05-ready-to-drink.md]" in line for line in proof)
    assert any("[09-incident-2026-09-frost.md]" in line for line in proof)


def test_category_inheritance(app):
    kg = app.build_gold()
    assert ("huila-sunrise", "inCategory", "whole-bean-coffee") in kg.facts


# --- GraphRAG ----------------------------------------------------------------
def test_entity_linking_prefers_longest_match(app):
    kg = app.build_gold()
    assert graphrag.link_entities("What did the frost in Huila do?", kg) == ["inc-2026-09"]
    assert graphrag.link_entities("Is Fernhill Roastery in Fernhill?", kg) == ["fernhill-roastery", "fernhill"]


def test_local_search_finds_the_two_hop_answer(app):
    kg = app.build_gold()
    ctx = graphrag.local_search("Which stores sell a product affected by incident INC-2026-07?", kg).text(kg)
    assert "Quillon Café Pier Street (Store) sells Vanilla Dairy Latte" in ctx
    assert "Quillon Café Old Mill (Store) sells Vanilla Dairy Latte" in ctx


def test_local_search_without_entities_says_so(app):
    kg = app.build_gold()
    assert "no known entities" in graphrag.local_search("Who is the CEO?", kg).text(kg)


def test_communities_split_the_graph(app):
    comms = graphrag.communities(app.build_gold())
    assert len(comms) >= 4
    members = [m for c in comms for m in c.members]
    assert len(members) == len(set(members))  # each entity in exactly one community


def test_global_answer_maps_then_reduces(app):
    kg = app.build_gold()
    comms = graphrag.communities(kg)
    graphrag.summarize(kg, comms, None)

    def fake(prompt: str) -> str:
        if prompt.startswith("Question:") and "Report:" in prompt:
            hit = "INC-" in prompt
            return json.dumps({"points": ["an incident"] if hit else [], "score": 80 if hit else 0})
        return "Summary of the incidents."

    llm = ScriptedLLM(fake)
    text, partials = graphrag.global_answer("What are the risks?", comms, llm)
    assert text == "Summary of the incidents."
    assert len(partials) == len(comms)  # one map call per community, then one reduce


# --- extraction --------------------------------------------------------------
def test_extraction_validates_against_ontology(app):
    kg = KnowledgeGraph()
    kg.add_taxonomy(app.taxonomy)
    raw = {"entities": [{"name": "Oatwell Mills", "type": "ingredient supplier"},
                        {"name": "Oat Base", "type": "Ingredient"},
                        {"name": "Greenbasket Markets", "type": "Retailer"}],
           "facts": [{"subject": "Oatwell Mills", "relation": "supplies", "object": "Oat Base"},
                     {"subject": "Oat Base", "relation": "suppliedBy", "object": "Oatwell Mills"},
                     {"subject": "Greenbasket Markets", "relation": "supplies", "object": "Oat Base"},
                     {"subject": "Oat Base", "relation": "tastes", "object": "Oatwell Mills"}]}
    report = ExtractionReport()
    apply_extraction(kg, raw, "doc.md", app.ontology, report)
    assert report.kept == ["Oatwell Mills supplies Oat Base"]  # the inverse duplicate is folded in
    assert any("needs a subject of type Supplier" in r for r in report.rejected)
    assert any("relation not in the ontology" in r for r in report.rejected)


def test_extraction_merges_name_variants(app):
    kg = KnowledgeGraph()
    report = ExtractionReport()
    raw1 = {"entities": [{"name": "Huila Washed Caturra", "type": "GreenCoffeeLot"}], "facts": []}
    raw2 = {"entities": [{"name": "Huila Washed Caturra lot", "type": "Ingredient"}], "facts": []}
    apply_extraction(kg, raw1, "a.md", app.ontology, report)
    apply_extraction(kg, raw2, "b.md", app.ontology, report)
    assert len(kg.entities) == 1 and report.merged


def test_score_against_gold(app):
    gold = app.build_gold()
    assert score(gold, gold)["f1"] == 1.0


# --- end to end ----------------------------------------------------------------
def test_graph_beats_text_on_multi_hop_context(app):
    q = "Which products are affected by the frost in Huila?"
    must = ["Huila Sunrise", "Morning Harbor Blend", "Morning Harbor Ground", "Hazelnut Oat Latte"]
    graph_ctx = app.context(q, "graph")
    assert all(m in graph_ctx for m in must)


def test_repairs_flip_backwards_facts_and_type_from_range(app):
    kg = KnowledgeGraph()
    kg.add_taxonomy(app.taxonomy)
    raw = {"entities": [{"name": "Whole Milk", "type": "Ingredient"},
                        {"name": "Sidama Bloom", "type": "Product"},
                        {"name": "Quillon Café Old Mill", "type": "Store"}],
           "facts": [{"subject": "Sidama Bloom", "relation": "sells", "object": "Quillon Café Old Mill"},
                     {"subject": "Whole Milk", "relation": "containsAllergen", "object": "milk"},
                     {"subject": "Whole Milk", "relation": "uses", "object": "GreenCoffeeLot"}]}
    report = ExtractionReport()
    apply_extraction(kg, raw, "doc.md", app.ontology, report)
    assert ("quillon-cafe-old-mill", "sells", "sidama-bloom") in kg.facts
    assert kg.entities["milk"].type == "Allergen"
    assert "greencoffeelot" not in kg.entities  # a class name is never made into a thing
    strict = KnowledgeGraph()
    apply_extraction(strict, raw, "doc.md", app.ontology, r2 := ExtractionReport(), repair=False)
    assert not r2.repaired and len(r2.rejected) == 3


def test_names_never_merge_across_unrelated_types(app):
    kg = KnowledgeGraph()
    kg.add_taxonomy(app.taxonomy)  # has a Category called "Cold Brew"
    raw = {"entities": [{"name": "Quillon Cold Brew", "type": "Product"}], "facts": []}
    apply_extraction(kg, raw, "doc.md", app.ontology, ExtractionReport())
    assert kg.entities["quillon-cold-brew"].type == "Product"


def test_evidence_is_the_path_from_question_to_answer(app):
    kg = app.build_gold()
    q = "Which stores sell a product affected by incident INC-2026-07?"
    lines = graphrag.evidence("Quillon Café Pier Street", graphrag.local_search(q, kg), kg)
    assert any("INC-2026-07 (Incident) affects Vanilla Dairy Latte" in l for l in lines)
    assert any("Quillon Café Pier Street (Store) sells Vanilla Dairy Latte" in l for l in lines)
