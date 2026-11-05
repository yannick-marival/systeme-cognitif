from pathlib import Path
import run_second_market_collection as collection


def test_collection_paths_are_market_isolated():
    assert collection.IMPORTS.parts[-3:] == ("FR_DOG_CAR_TRAVEL_ACCESSORIES", "opportunity_imports")[-3:] if False else collection.IMPORTS.name == "opportunity_imports"
    assert "second_market_pilot" in collection.IMPORTS.parts
    assert "FR_DOG_CAR_TRAVEL_ACCESSORIES" in collection.IMPORTS.parts
    assert collection.IMPORTS != collection.ROOT / "opportunity_imports"


def test_ebay_requires_explicit_network_confirmation(capsys):
    rc = collection.main(["ebay"])
    assert rc == 2
    assert "--confirm-network" in capsys.readouterr().out


def test_youtube_requires_explicit_network_confirmation(capsys):
    rc = collection.main(["youtube"])
    assert rc == 2
    assert "--confirm-network" in capsys.readouterr().out


def test_manual_trends_instructions_are_versioned():
    path = collection.BASE / "GOOGLE_TRENDS_MANUAL_EXPORT.md"
    text = path.read_text(encoding="utf-8")
    assert "2025-09-12" in text and "2026-09-12" in text
    assert "rampe voiture chien" in text
    assert "siège voiture chien" in text


def test_second_market_missing_actions_use_declared_pilot_window():
    from opportunity_engine.market_pilot import load_pilot
    from opportunity_engine.real_data_validation import validate_real_imports

    pilot = load_pilot(collection.ROOT / "pilot_dog_car_travel_5_seeds.json")
    missing = collection.ROOT / "tests" / "__definitely_missing_second_market_export__.json"
    readiness = validate_real_imports(
        search_path=missing,
        marketplace_path=missing,
        community_path=missing,
        pilot=pilot,
        credentials={"EBAY_CLIENT_ID": True, "EBAY_CLIENT_SECRET": True, "YOUTUBE_API_KEY": True},
    )
    actions = readiness.report["MISSING_HUMAN_ACTIONS"]
    assert "2025-09-12 to 2026-09-12" in actions
    assert "2025-09-09 to 2026-09-09" not in actions
