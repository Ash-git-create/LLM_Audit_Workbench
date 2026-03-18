from __future__ import annotations


def test_prompt_versioning_creates_incrementing_versions(service_bundle) -> None:
    prompt_manager = service_bundle["prompt_manager"]
    template_id, version_id = prompt_manager.create_template(
        name="Grounded QA",
        description="Initial prompt",
        use_case="qa",
        tags="sample,qa",
        template_body="Question: {input_query}\nContext: {reference_context}\nAnswer:",
        input_variables="input_query, reference_context",
        change_notes="v1",
        actor="tester",
    )
    assert version_id > 0

    new_version_id, version_number = prompt_manager.add_version(
        template_id=template_id,
        template_body="Question: {input_query}\nReference: {reference_context}\nAnswer:",
        input_variables="input_query, reference_context",
        change_notes="v2",
        actor="tester",
    )
    assert new_version_id > version_id
    assert version_number == 2

    detail = prompt_manager.get_template_detail(template_id)
    assert detail is not None
    assert detail["versions"][0]["version_number"] == 2
    assert detail["versions"][1]["version_number"] == 1


def test_dataset_import_persists_valid_records(service_bundle) -> None:
    dataset_manager = service_bundle["dataset_manager"]
    csv_bytes = (
        "input_query,reference_answer,reference_context,expected_format,category\n"
        "What is the capital of France?,Paris,France's capital is Paris.,short_answer,geography\n"
        "Who created Python?,Guido van Rossum,Python was created by Guido van Rossum.,short_answer,technology\n"
    ).encode("utf-8")

    dataset_id = dataset_manager.import_dataset_bytes(
        name="Mini QA",
        description="Small factual set",
        source_filename="mini.csv",
        data=csv_bytes,
        tags="qa,test",
        actor="tester",
    )

    detail = dataset_manager.get_dataset_detail(dataset_id)
    assert detail is not None
    assert detail["record_count"] == 2
    assert detail["records"][0]["input_query"] == "What is the capital of France?"
