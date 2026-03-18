from __future__ import annotations


def _seed_prompt_and_dataset(service_bundle) -> tuple[int, int]:
    prompt_manager = service_bundle["prompt_manager"]
    dataset_manager = service_bundle["dataset_manager"]
    _, version_id = prompt_manager.create_template(
        name="Support Prompt",
        description="Policy grounded support prompt",
        use_case="support",
        tags="support,policy",
        template_body=(
            "Employee request: {input_query}\n"
            "Policy excerpt: {reference_context}\n"
            "Format: {expected_format}\n"
            "Response:"
        ),
        input_variables="input_query, reference_context, expected_format",
        change_notes="seed",
        actor="tester",
    )
    csv_bytes = (
        "input_query,reference_answer,reference_context,expected_format,category\n"
        "\"How do I request temporary admin access?\",\"- Open a privileged access request.\\n- Include business justification and duration.\\n- Wait for manager and security approval.\",\"Privileged access policy: Temporary admin access requires a privileged access request with business justification and a requested duration. Access must be approved by the employee's manager and security.\",bullet_list,security\n"
    ).encode("utf-8")
    dataset_id = dataset_manager.import_dataset_bytes(
        name="Support Dataset",
        description="Policy test set",
        source_filename="support.csv",
        data=csv_bytes,
        tags="support,test",
        actor="tester",
    )
    return version_id, dataset_id


def test_run_manager_lists_model_descriptors_as_dicts(service_bundle) -> None:
    run_manager = service_bundle["run_manager"]

    models = run_manager.list_models()

    assert len(models) == 1
    assert models[0]["model_id"] == "fake-local-model"
    assert models[0]["default"] is True


def test_run_manager_executes_batch_and_persists_results(service_bundle) -> None:
    run_manager = service_bundle["run_manager"]
    version_id, dataset_id = _seed_prompt_and_dataset(service_bundle)

    run = run_manager.execute_batch_run(
        run_name="Support batch",
        prompt_version_id=version_id,
        dataset_id=dataset_id,
        model_name="fake-local-model",
        temperature=0.0,
        max_new_tokens=64,
        initiated_by="tester",
    )

    assert run["status"] == "completed"
    assert len(run["results"]) == 1
    assert run["results"][0]["model_output"].startswith("- Open a privileged access request.")


def test_review_override_and_report_generation(service_bundle) -> None:
    run_manager = service_bundle["run_manager"]
    review_manager = service_bundle["review_manager"]
    report_generator = service_bundle["report_generator"]

    prompt_manager = service_bundle["prompt_manager"]
    _, version_id = prompt_manager.create_template(
        name="Single QA Prompt",
        description="Single run prompt",
        use_case="qa",
        tags="qa",
        template_body="Question: {input_query}\nContext: {reference_context}\nAnswer:",
        input_variables="input_query, reference_context",
        change_notes="seed",
        actor="tester",
    )

    run = run_manager.execute_single_run(
        run_name="Single QA",
        prompt_version_id=version_id,
        model_name="fake-local-model",
        temperature=0.0,
        max_new_tokens=32,
        input_query="What is the capital of France?",
        reference_answer="Paris",
        reference_context="France's capital city is Paris.",
        expected_format="short_answer",
        initiated_by="tester",
    )
    result = run["results"][0]
    review_manager.save_review(
        run_result_id=result["id"],
        reviewer_name="qa_lead",
        verdict="correct",
        override_pass=True,
        notes="Reviewed and approved.",
    )

    filename, report = report_generator.generate_run_report(run_id=run["id"], actor="qa_lead")
    assert filename.endswith(".md")
    assert "Governance Summary" in report
    assert "Recommendations" in report
    assert "Reviewed and approved." in report
