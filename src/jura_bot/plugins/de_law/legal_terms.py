# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Legal terms that must stay readable: courts, authorities, statutes, abbreviations,
countries and federal states. Keeping them is what makes a legal assessment possible.

Trade-off (docs/governance/risk_register.md): a court's seat ("Landgericht Köln") stays
readable. It is public information about the forum, not about a party.
"""

from __future__ import annotations

import regex

COURT = regex.compile(
    r"\b(?:Bundes|Ober|Land|Amts|Verwaltungs|Oberverwaltungs|Sozial|Landessozial|Bundessozial|"
    r"Arbeits|Landesarbeits|Bundesarbeits|Finanz|Bundesfinanz|Bundesverfassungs|Verfassungs|"
    r"Staats|Kammer|Schieds|Patent|Bundespatent)?(?:gericht|gerichtshof)\b"
    r"|\b(?:BGH|BVerfG|BVerwG|BAG|BSG|BFH|BPatG|OLG|LG|AG|VG|OVG|VGH|LAG|LSG|SG|FG|"
    r"KG|EuGH|EGMR|EuG|ECJ|ECHR|CJEU)\b",
    regex.IGNORECASE,
)
COURT_BEFORE = regex.compile(
    r"(?:gericht|gerichtshof|\bBGH|\bOLG|\bLG|\bAG|\bVG|\bOVG|\bVGH|\bLAG|\bLSG|\bSG|\bFG|\bKG)"
    r"\s*(?:\p{L}+\s+)?$",
    regex.IGNORECASE,
)
AUTHORITY = regex.compile(
    r"\b(?:Finanzamt|Jobcenter|Bundesagentur\s+für\s+Arbeit|Agentur\s+für\s+Arbeit|"
    r"Bundesamt|Landesamt|Ministerium|Bundesministerium|Staatsanwaltschaft|Generalstaatsanwaltschaft|"
    r"Polizeipräsidium|Ausländerbehörde|Standesamt|Grundbuchamt|Handelsregister|"
    r"Bundesnetzagentur|Bundeskartellamt|Datenschutzbehörde|Landesbeauftragte|"
    r"Bundesbeauftragte|Deutsche\s+Rentenversicherung|Bundestag|Bundesrat|Landtag|"
    r"Europäische\s+Kommission|European\s+Commission|Europäisches\s+Parlament)\b",
    regex.IGNORECASE,
)
STATUTES = frozenset(
    s.casefold()
    for s in (
        "BGB StGB ZPO GG HGB AO SGB VwGO VwVfG StPO InsO GmbHG AktG UWG BDSG DSGVO DS-GVO GDPR "
        "EStG UStG KStG GewStG KSchG BetrVG TzBfG AGG WEG FamFG ArbGG BVerfGG EGBGB ProdHaftG "
        "StVG StVO MuSchG BEEG BUrlG EntgFG MiLoG ArbZG GewO PAngV TMG TTDSG TDDDG UrhG MarkenG "
        "PatG KUG IfSG AufenthG AsylG StAG BauGB BauNVO VwZG GVG RVG GKG JVEG ZVG FGO SGG "
        "AEUV EUV GRCh EMRK ECHR TFEU KI-VO AI-Act DSA DMA"
    ).split()
)
ABBREVIATIONS = frozenset(
    s.casefold()
    for s in (
        "Az Az. Abs Abs. Nr Nr. Rn Rn. Rdnr Rz Urt Urt. Beschl Beschl. Art Art. Kl Bekl ff "
        "aaO a.a.O. vgl vgl. ggf iVm i.V.m. Fn Hs Satz Alt Alt. Var Bl Anl Anlage "
        "Kläger Klägerin Beklagte Beklagter Beklagten Zeuge Zeugin Tel Tel. Fax "
        "Plaintiff Defendant Claimant Respondent Witness Court Judge"
    ).split()
)
PLACES = frozenset(
    s.casefold()
    for s in (
        "Deutschland|Bundesrepublik Deutschland|Germany|Federal Republic of Germany|Österreich|"
        "Austria|Schweiz|Switzerland|Europa|Europe|Europäische Union|European Union|EU|"
        "Baden-Württemberg|Bayern|Bavaria|Berlin|Brandenburg|Bremen|Hamburg|Hessen|"
        "Mecklenburg-Vorpommern|Niedersachsen|Nordrhein-Westfalen|NRW|Rheinland-Pfalz|"
        "Saarland|Sachsen|Sachsen-Anhalt|Schleswig-Holstein|Thüringen|"
        "Frankreich|France|Italien|Italy|Spanien|Spain|Polen|Poland|Niederlande|Netherlands|"
        "Belgien|Belgium|Luxemburg|Luxembourg|Dänemark|Denmark|Tschechien|Czechia|Türkei|"
        "Turkey|Türkiye|Ukraine|Russland|Russia|Rumänien|Romania|Griechenland|Greece|"
        "Portugal|Vereinigtes Königreich|United Kingdom|UK|USA|Vereinigte Staaten|United States"
    ).split("|")
)


def is_allowed(entity_type: str, text: str, start: int, end: int) -> bool:
    span = text[start:end].strip()
    folded = span.casefold()
    if folded in STATUTES or folded in ABBREVIATIONS:
        return True
    if entity_type in {"LOCATION", "ORGANIZATION"} and (COURT.match(span) or AUTHORITY.match(span)):
        return True  # "Landgericht Köln", "Finanzamt Bochum-Mitte"; not "Beispiel AG"
    if COURT.fullmatch(span) or AUTHORITY.fullmatch(span):
        return True  # NER occasionally labels a bare court name as a person
    if entity_type == "LOCATION":
        if folded in PLACES:
            return True
        if COURT_BEFORE.search(text[max(0, start - 40) : start]):
            return True  # "Landgericht Köln", "LG Köln": the forum, not a party
        if regex.search(r"\b(?:Finanzamt|Jobcenter|Staatsanwaltschaft)\s*$", text[:start]):
            return True
    return False
