from collections import Counter
import json

import numpy as np
import pytest

import service.main as main_module
from service.career import (
    CAREER_METRICS_PATH,
    CAREER_MODEL_PATH,
    SCORE_NOTE,
    CareerState,
    generate_synthetic_profiles,
    load_onet_data,
    locate_onet_dir,
    preprocess_onet,
    validate_profile_input,
    vectorize_profile,
)

SOFTWARE_PROFILE = {
    "interests": ["Investigative", "Conventional"],
    "skills": [
        "Programming",
        "Critical Thinking",
        "Complex Problem Solving",
        "Systems Analysis",
        "Active Learning",
        "Technology Design",
    ],
    "abilities": [
        "Deductive Reasoning",
        "Inductive Reasoning",
        "Information Ordering",
        "Visualization",
        "Problem Sensitivity",
    ],
    "subjects": ["Technology & Computing", "Mathematics", "Science"],
    "tech_areas": ["Software Development", "Data, Databases & Analytics"],
    "software_tools": [
        "Python",
        "Structured query language SQL",
        "Git",
        "Docker",
        "Linux",
        "Microsoft Excel",
    ],
}

NURSE_PROFILE = {
    "interests": ["Social", "Investigative", "Realistic"],
    "skills": [
        "Active Listening",
        "Service Orientation",
        "Social Perceptiveness",
        "Critical Thinking",
        "Monitoring",
        "Reading Comprehension",
    ],
    "abilities": [
        "Oral Comprehension",
        "Oral Expression",
        "Problem Sensitivity",
        "Deductive Reasoning",
        "Speech Clarity",
        "Speech Recognition",
    ],
    "subjects": ["Science", "Social Sciences & Helping", "Language & Communication"],
    "tech_areas": ["Scientific, Industrial & Healthcare", "Communication & Collaboration"],
    "software_tools": [],
}

DESIGN_PROFILE = {
    "interests": ["Artistic", "Investigative", "Enterprising"],
    "skills": [
        "Active Listening",
        "Critical Thinking",
        "Reading Comprehension",
        "Writing",
        "Speaking",
        "Judgment and Decision Making",
    ],
    "abilities": [
        "Originality",
        "Fluency of Ideas",
        "Visual Color Discrimination",
        "Near Vision",
        "Oral Comprehension",
    ],
    "subjects": ["Arts & Design", "Language & Communication"],
    "tech_areas": ["Design, CAD & Media"],
    "software_tools": ["Adobe Photoshop", "Adobe Illustrator", "Adobe InDesign", "Adobe Acrobat"],
}

RECOMMENDATION_KEYS = {
    "occupation_code",
    "title",
    "score",
    "description",
    "explanation",
    "matching_skills",
    "skills_to_improve",
    "relevant_abilities",
    "matching_abilities",
    "matching_interests",
    "matching_subjects",
    "related_software",
}


@pytest.fixture(scope="module")
def artifact():
    return preprocess_onet(load_onet_data(locate_onet_dir()))


@pytest.fixture(scope="module")
def career_state():
    state = CareerState()
    state.load()
    assert state.loaded, state.load_error
    return state


def test_onet_preprocessing_builds_supported_feature_matrix(artifact):
    profiles = artifact["profiles"]
    assert profiles.shape == (910, 187)
    assert profiles.dtype == np.float32
    assert np.isfinite(profiles).all()
    assert float(profiles.min()) >= 0.0
    assert float(profiles.max()) <= 1.0
    assert len(artifact["occupation_ids"]) == len(set(artifact["occupation_ids"])) == 910

    groups = artifact["feature_groups"]
    assert {group: len(names) for group, names in groups.items()} == {
        "skills": 35,
        "abilities": 52,
        "interests": 6,
        "subjects": 8,
        "tech_areas": 9,
        "software_tools": 77,
    }
    assert len(artifact["feature_names"]) == len(set(artifact["feature_names"])) == 187
    assert [name for names in groups.values() for name in names] == artifact["feature_names"]

    index = artifact["feature_index"]
    tech = profiles[:, [index[name] for name in groups["tech_areas"]]]
    np.testing.assert_allclose(tech.sum(axis=1), 1.0, atol=1e-5)
    tools = profiles[:, [index[name] for name in groups["software_tools"]]]
    assert set(np.unique(tools)) <= {0.0, 1.0}
    assert int((tools.sum(axis=1) > 0).sum()) >= 880

    assert Counter(artifact["skill_categories"].values()) == {
        "Essential": 10,
        "Transferable": 25,
    }
    assert Counter(artifact["ability_categories"].values()) == {
        "Cognitive": 21,
        "Psychomotor": 10,
        "Physical": 9,
        "Sensory": 12,
    }
    for code in artifact["occupation_ids"]:
        metadata = artifact["occupations"][code]
        assert metadata["title"]
        assert metadata["description"]
        related = metadata["related_software"]
        assert len(related) <= 6
        assert len(related) == len(set(related))


def test_options_cover_all_feature_groups(career_state):
    options = career_state.options()
    assert options["occupation_count"] == 910
    assert options["score_note"] == SCORE_NOTE
    assert [item["name"] for item in options["interests"]] == [
        "Realistic",
        "Investigative",
        "Artistic",
        "Social",
        "Enterprising",
        "Conventional",
    ]
    assert Counter(item["category"] for item in options["skills"]) == {
        "Essential": 10,
        "Transferable": 25,
    }
    assert Counter(item["category"] for item in options["abilities"]) == {
        "Cognitive": 21,
        "Psychomotor": 10,
        "Physical": 9,
        "Sensory": 12,
    }
    assert len(options["subjects"]) == 8
    assert len(options["tech_areas"]) == 9
    assert len(options["software_tools"]) == len(set(options["software_tools"])) == 77
    described = options["interests"] + options["subjects"] + options["tech_areas"]
    assert all(item["description"] for item in described)


def test_synthetic_profile_generation_is_deterministic(artifact):
    first, labels = generate_synthetic_profiles(artifact, samples_per_occupation=2, seed=7)
    second, labels_again = generate_synthetic_profiles(artifact, samples_per_occupation=2, seed=7)
    np.testing.assert_array_equal(first, second)
    assert (labels == labels_again).all()
    assert first.shape == (1820, 187)
    assert set(np.unique(first)) <= {0.0, 1.0}
    codes = artifact["occupation_ids"]
    assert list(labels[:4]) == [codes[0]] * 2 + [codes[1]] * 2

    groups = artifact["feature_groups"]
    index = artifact["feature_index"]
    for group in ("skills", "abilities", "interests", "subjects", "tech_areas"):
        counts = first[:, [index[name] for name in groups[group]]].sum(axis=1)
        assert counts.min() >= 1
    tool_counts = first[:, [index[name] for name in groups["software_tools"]]].sum(axis=1)
    assert ((tool_counts == 0) | ((tool_counts >= 2) & (tool_counts <= 7))).all()

    other, _ = generate_synthetic_profiles(artifact, samples_per_occupation=2, seed=8)
    assert not np.array_equal(first, other)


def test_career_metrics_and_model_artifact_are_consistent(career_state):
    assert CAREER_MODEL_PATH.is_file()
    metrics = json.loads(CAREER_METRICS_PATH.read_text(encoding="utf-8"))
    bundle = career_state.bundle
    assert metrics["model_name"] == "career_mlp"
    assert metrics["dataset"]["supported_occupations"] == len(bundle["occupation_ids"]) == 910
    assert metrics["architecture"]["model_type"] == "MLPClassifier"
    assert metrics["architecture"]["hidden_layer_sizes"] == [128, 64]
    assert metrics["architecture"]["input_units"] == len(bundle["feature_names"]) == 187
    assert metrics["architecture"]["output_units"] == 910
    assert metrics["architecture"]["scaler"] == "StandardScaler"

    mlp = bundle["model"].named_steps["mlp"]
    assert list(mlp.hidden_layer_sizes) == [128, 64]
    assert mlp.activation == "relu"
    assert mlp.out_activation_ == "softmax"
    assert mlp.n_features_in_ == 187
    assert mlp.n_outputs_ == 910
    assert metrics["results"]["top5_accuracy"] > metrics["results"]["top1_accuracy"] > 0.15
    assert metrics["results"]["top5_accuracy"] >= 0.4


def test_career_recommend_endpoint_returns_grounded_top_five(client):
    response = client.post("/career/recommend", json=SOFTWARE_PROFILE)
    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == {"occupation_count", "recommendations", "score_note"}
    assert body["occupation_count"] == 910
    assert body["score_note"] == SCORE_NOTE

    recommendations = body["recommendations"]
    assert len(recommendations) == 5
    assert len({rec["occupation_code"] for rec in recommendations}) == 5
    scores = [rec["score"] for rec in recommendations]
    assert scores == sorted(scores, reverse=True)
    assert all(0.0 <= score <= 1.0 for score in scores)
    assert sum(scores) <= 1.0001
    assert recommendations[0]["occupation_code"].startswith("15-")

    for rec in recommendations:
        assert set(rec) == RECOMMENDATION_KEYS
        assert rec["title"]
        assert rec["description"]
        assert rec["occupation_code"][2] == "-" and rec["occupation_code"][7] == "."
        assert set(rec["matching_skills"]) <= set(SOFTWARE_PROFILE["skills"])
        assert set(rec["matching_abilities"]) <= set(SOFTWARE_PROFILE["abilities"])
        assert set(rec["matching_interests"]) <= set(SOFTWARE_PROFILE["interests"])
        assert set(rec["matching_subjects"]) <= set(SOFTWARE_PROFILE["subjects"])
        assert not set(rec["skills_to_improve"]) & set(SOFTWARE_PROFILE["skills"])
        assert not set(rec["matching_skills"]) & set(rec["skills_to_improve"])
        assert len(rec["matching_skills"]) <= 6
        assert len(rec["skills_to_improve"]) <= 5
        assert 1 <= len(rec["relevant_abilities"]) <= 5
        assert len(rec["matching_abilities"]) <= 6
        assert len(rec["related_software"]) == len(set(rec["related_software"])) <= 6

        explanation = rec["explanation"]
        assert explanation.startswith("This occupation ")
        if rec["matching_skills"]:
            assert "matches your selected skills" in explanation
            assert rec["matching_skills"][0] in explanation
        if rec["matching_interests"]:
            assert "aligns with your interest in" in explanation
        if rec["matching_subjects"]:
            assert "overlaps with your subject choices" in explanation
        if rec["matching_abilities"]:
            assert "uses abilities you selected" in explanation
        if rec["skills_to_improve"]:
            assert "Skills to build: " in explanation
            assert rec["skills_to_improve"][0] in explanation

    repeat = client.post("/career/recommend", json=SOFTWARE_PROFILE)
    assert repeat.status_code == 200
    assert repeat.json() == body


def test_profiles_without_software_tools_are_supported(client, career_state):
    payload = {key: value for key, value in SOFTWARE_PROFILE.items() if key != "software_tools"}
    response = client.post("/career/recommend", json=payload)
    assert response.status_code == 200, response.text
    assert len(response.json()["recommendations"]) == 5

    response = client.post("/career/recommend", json=dict(payload, software_tools=[]))
    assert response.status_code == 200, response.text

    for profile, families in (
        (SOFTWARE_PROFILE, {"15", "17"}),
        (NURSE_PROFILE, {"29", "31"}),
        (DESIGN_PROFILE, {"27"}),
    ):
        result = career_state.recommend(profile)
        recommendations = result["recommendations"]
        assert len(recommendations) == 5
        assert recommendations[0]["occupation_code"][:2] in families
        assert recommendations[0]["score"] > 0.1
        assert recommendations[0]["explanation"].startswith("This occupation ")


def test_profile_validation_cleans_duplicates_and_vectorizes(career_state):
    payload = {
        "interests": ["Investigative", "Investigative"],
        "skills": ["Programming", "Programming", "Critical Thinking"],
        "abilities": ["Deductive Reasoning"],
        "subjects": ["Science"],
        "tech_areas": ["Software Development"],
        "software_tools": ["Python", "Python"],
    }
    cleaned = validate_profile_input(payload, career_state.options())
    assert cleaned["interests"] == ["Investigative"]
    assert cleaned["skills"] == ["Programming", "Critical Thinking"]
    assert cleaned["software_tools"] == ["Python"]

    vector = vectorize_profile(
        cleaned, career_state.bundle["feature_index"], len(career_state.bundle["feature_names"])
    )
    assert vector.shape == (187,)
    assert float(vector.sum()) == 7.0
    assert set(np.unique(vector)) <= {0.0, 1.0}
    index = career_state.bundle["feature_index"]
    for key in (
        "skill::Programming",
        "skill::Critical Thinking",
        "ability::Deductive Reasoning",
        "interest::Investigative",
        "subject::Science",
        "tech_area::Software Development",
        "tool::Python",
    ):
        assert vector[index[key]] == 1.0
    assert vector[index["skill::Writing"]] == 0.0


def test_career_endpoint_validation_errors(client):
    response = client.post(
        "/career/recommend",
        json={"interests": [], "skills": [], "abilities": [], "subjects": [], "tech_areas": []},
    )
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    details = {detail["field"]: detail for detail in error["details"]}
    assert set(details) == {"interests", "skills", "abilities", "subjects", "tech_areas"}
    assert all(detail["type"] == "missing" for detail in details.values())
    assert details["interests"]["message"] == "Select at least one interest."
    assert details["skills"]["message"] == "Select at least one skill."
    assert details["abilities"]["message"] == "Select at least one ability."
    assert details["subjects"]["message"] == "Select at least one subject."
    assert details["tech_areas"]["message"] == "Select at least one technology area."

    payload = dict(
        SOFTWARE_PROFILE,
        skills=["Underwater Basket Weaving", "Programming"],
        software_tools=["Definitely Not A Tool"],
    )
    response = client.post("/career/recommend", json=payload)
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    details = {detail["field"]: detail for detail in error["details"]}
    assert set(details) == {"skills", "software_tools"}
    assert details["skills"]["type"] == "unknown_value"
    assert "Unknown skill option: 'Underwater Basket Weaving'." == details["skills"]["message"]
    assert details["software_tools"]["type"] == "unknown_value"
    assert (
        "Unknown software tool option: 'Definitely Not A Tool'."
        == details["software_tools"]["message"]
    )

    options = client.get("/career/options").json()
    too_many_skills = [item["name"] for item in options["skills"]] + ["Programming"]
    response = client.post("/career/recommend", json=dict(SOFTWARE_PROFILE, skills=too_many_skills))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"

    response = client.post("/career/recommend", json=dict(SOFTWARE_PROFILE, unexpected=[]))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_career_options_and_recommend_require_loaded_model(client, monkeypatch):
    monkeypatch.setattr(main_module.career_state, "bundle", None)

    response = client.get("/career/options")
    assert response.status_code == 503
    error = response.json()["error"]
    assert error["code"] == "career_model_not_loaded"
    assert "not loaded" in error["message"]

    response = client.post("/career/recommend", json=SOFTWARE_PROFILE)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "career_model_not_loaded"


def test_career_prediction_failure_is_generic_500(client, monkeypatch):
    def fail_predict_proba(_vector):
        raise RuntimeError("synthetic internal failure")

    monkeypatch.setattr(
        main_module.career_state.bundle["model"], "predict_proba", fail_predict_proba
    )
    response = client.post("/career/recommend", json=SOFTWARE_PROFILE)
    assert response.status_code == 500
    error = response.json()["error"]
    assert error["code"] == "career_prediction_failed"
    assert error["message"] == "The career model could not score this profile."
    assert "synthetic internal failure" not in response.text


def test_career_endpoints_follow_service_api_key(client, monkeypatch):
    monkeypatch.setattr(main_module, "SERVICE_API_KEY", "test-secret")

    assert client.get("/career/options").status_code == 401
    assert client.post("/career/recommend", json=SOFTWARE_PROFILE).status_code == 401

    headers = {"X-API-Key": "test-secret"}
    assert client.get("/career/options", headers=headers).status_code == 200
    assert client.post("/career/recommend", json=SOFTWARE_PROFILE, headers=headers).status_code == 200
    assert client.get("/health").json()["career_model_loaded"] is True
