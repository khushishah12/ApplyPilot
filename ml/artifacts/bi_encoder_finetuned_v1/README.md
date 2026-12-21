---
tags:
- sentence-transformers
- sentence-similarity
- feature-extraction
- dense
- generated_from_trainer
- dataset_size:372
- loss:CosineSimilarityLoss
- loss:MultipleNegativesRankingLoss
base_model: sentence-transformers/all-MiniLM-L6-v2
widget:
- source_sentence: 'Resume Focus: Analytics & SQL Skills: SQL, Pandas, Python, dbt,
    Agile, Team Collaboration Summary: BI & warehouse modeling specialist. Graduating
    2026, prefers remote work. Projects: Warehouse schema optimization in PostgreSQL
    and dbt.'
  sentences:
  - 'Role: Analytics Engineer (dbt / Snowflake) Company: WarehouseIO Context: full_time,
    remote, Remote Required Skills: SQL, dbt, Snowflake, Python Preferred Skills:
    Apache Airflow, Pandas Responsibilities: Model clean analytics tables in dbt and
    Snowflake. Description: Analytics engineering role building SQL transformations
    and data quality tests.'
  - 'Role: Software Engineering Intern (Backend) Company: CoreStack Context: internship,
    remote, Remote Required Skills: Python, SQL, Docker, REST API, PostgreSQL Preferred
    Skills: FastAPI, Redis Responsibilities: Develop API endpoints, database migrations,
    and automated tests. Description: Backend software engineering internship working
    on Python APIs and PostgreSQL.'
  - 'Role: Analytics Engineer (dbt / Snowflake) Company: WarehouseIO Context: full_time,
    remote, Remote Required Skills: SQL, dbt, Snowflake, Python Preferred Skills:
    Apache Airflow, Pandas Responsibilities: Model clean analytics tables in dbt and
    Snowflake. Description: Analytics engineering role building SQL transformations
    and data quality tests.'
- source_sentence: 'Resume Focus: Analytics & SQL Skills: SQL, Pandas, Python, dbt,
    Communication, Problem Solving Summary: BI & warehouse modeling specialist. Graduating
    2026, prefers hybrid work. Projects: Warehouse schema optimization in PostgreSQL
    and dbt.'
  sentences:
  - 'Role: Analytics Engineer (dbt / Snowflake) Company: WarehouseIO Context: full_time,
    remote, Remote Required Skills: SQL, dbt, Snowflake, Python Preferred Skills:
    Apache Airflow, Pandas Responsibilities: Model clean analytics tables in dbt and
    Snowflake. Description: Analytics engineering role building SQL transformations
    and data quality tests.'
  - 'Role: Analytics Engineer (dbt / Snowflake) Company: WarehouseIO Context: full_time,
    remote, Remote Required Skills: SQL, dbt, Snowflake, Python Preferred Skills:
    Apache Airflow, Pandas Responsibilities: Model clean analytics tables in dbt and
    Snowflake. Description: Analytics engineering role building SQL transformations
    and data quality tests.'
  - 'Role: Software Engineering Intern (Backend) Company: CoreStack Context: internship,
    remote, Remote Required Skills: Python, SQL, Docker, REST API, PostgreSQL Preferred
    Skills: FastAPI, Redis Responsibilities: Develop API endpoints, database migrations,
    and automated tests. Description: Backend software engineering internship working
    on Python APIs and PostgreSQL.'
- source_sentence: 'Resume Focus: Analytics & SQL Skills: SQL, Pandas, Python, dbt,
    Agile, Team Collaboration Summary: BI & warehouse modeling specialist. Graduating
    2026, prefers remote work. Projects: Warehouse schema optimization in PostgreSQL
    and dbt.'
  sentences:
  - 'Role: Analytics Engineer (dbt / Snowflake) Company: WarehouseIO Context: full_time,
    remote, Remote Required Skills: SQL, dbt, Snowflake, Python Preferred Skills:
    Apache Airflow, Pandas Responsibilities: Model clean analytics tables in dbt and
    Snowflake. Description: Analytics engineering role building SQL transformations
    and data quality tests.'
  - 'Role: Analytics Engineer (dbt / Snowflake) Company: WarehouseIO Context: full_time,
    remote, Remote Required Skills: SQL, dbt, Snowflake, Python Preferred Skills:
    Apache Airflow, Pandas Responsibilities: Model clean analytics tables in dbt and
    Snowflake. Description: Analytics engineering role building SQL transformations
    and data quality tests.'
  - 'Role: Software Engineering Intern (Backend) Company: CoreStack Context: internship,
    remote, Remote Required Skills: Python, SQL, Docker, REST API, PostgreSQL Preferred
    Skills: FastAPI, Redis Responsibilities: Develop API endpoints, database migrations,
    and automated tests. Description: Backend software engineering internship working
    on Python APIs and PostgreSQL.'
- source_sentence: 'Resume Focus: Analytics & SQL Skills: SQL, Pandas, Python, dbt,
    Communication, Problem Solving Summary: BI & warehouse modeling specialist. Graduating
    2026, prefers hybrid work. Projects: Warehouse schema optimization in PostgreSQL
    and dbt.'
  sentences:
  - 'Role: Analytics Engineer (dbt / Snowflake) Company: WarehouseIO Context: full_time,
    remote, Remote Required Skills: SQL, dbt, Snowflake, Python Preferred Skills:
    Apache Airflow, Pandas Responsibilities: Model clean analytics tables in dbt and
    Snowflake. Description: Analytics engineering role building SQL transformations
    and data quality tests.'
  - 'Role: Analytics Engineer (dbt / Snowflake) Company: WarehouseIO Context: full_time,
    remote, Remote Required Skills: SQL, dbt, Snowflake, Python Preferred Skills:
    Apache Airflow, Pandas Responsibilities: Model clean analytics tables in dbt and
    Snowflake. Description: Analytics engineering role building SQL transformations
    and data quality tests.'
  - 'Role: Analytics Engineer (dbt / Snowflake) Company: WarehouseIO Context: full_time,
    remote, Remote Required Skills: SQL, dbt, Snowflake, Python Preferred Skills:
    Apache Airflow, Pandas Responsibilities: Model clean analytics tables in dbt and
    Snowflake. Description: Analytics engineering role building SQL transformations
    and data quality tests.'
- source_sentence: 'Resume Focus: Analytics & SQL Skills: SQL, Pandas, Python, dbt,
    Agile, Team Collaboration Summary: BI & warehouse modeling specialist. Graduating
    2026, prefers remote work. Projects: Warehouse schema optimization in PostgreSQL
    and dbt.'
  sentences:
  - 'Role: Software Engineering Intern (Backend) Company: CoreStack Context: internship,
    remote, Remote Required Skills: Python, SQL, Docker, REST API, PostgreSQL Preferred
    Skills: FastAPI, Redis Responsibilities: Develop API endpoints, database migrations,
    and automated tests. Description: Backend software engineering internship working
    on Python APIs and PostgreSQL.'
  - 'Role: Analytics Engineer (dbt / Snowflake) Company: WarehouseIO Context: full_time,
    remote, Remote Required Skills: SQL, dbt, Snowflake, Python Preferred Skills:
    Apache Airflow, Pandas Responsibilities: Model clean analytics tables in dbt and
    Snowflake. Description: Analytics engineering role building SQL transformations
    and data quality tests.'
  - 'Role: Frontend Engineer (React / TypeScript) Company: DesignCraft Context: full_time,
    remote, Remote Required Skills: TypeScript, JavaScript, React, Next.js, Tailwind
    CSS Preferred Skills: GraphQL Responsibilities: Develop accessible UI components
    and state management in React and Next.js. Description: Frontend role building
    polished web dashboards with TypeScript and Tailwind CSS.'
pipeline_tag: sentence-similarity
library_name: sentence-transformers
---

# SentenceTransformer based on sentence-transformers/all-MiniLM-L6-v2

This is a [sentence-transformers](https://www.SBERT.net) model finetuned from [sentence-transformers/all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2). It maps inputs to a 384-dimensional dense vector space and can be used for semantic textual similarity, semantic search, paraphrase mining, classification, clustering, and more.

## Model Details

### Model Description
- **Model Type:** Sentence Transformer
- **Base model:** [sentence-transformers/all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) <!-- at revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41 -->
- **Maximum Sequence Length:** 256 tokens
- **Output Dimensionality:** 384 dimensions
- **Similarity Function:** Cosine Similarity
- **Supported Modality:** Text
<!-- - **Training Dataset:** Unknown -->
<!-- - **Language:** Unknown -->
<!-- - **License:** Unknown -->

### Model Sources

- **Documentation:** [Sentence Transformers Documentation](https://sbert.net)
- **Repository:** [Sentence Transformers on GitHub](https://github.com/huggingface/sentence-transformers)
- **Hugging Face:** [Sentence Transformers on Hugging Face](https://huggingface.co/models?library=sentence-transformers)

### Full Model Architecture

```
SentenceTransformer(
  (0): Transformer({'transformer_task': 'feature-extraction', 'modality_config': {'text': {'method': 'forward', 'method_output_name': 'last_hidden_state'}}, 'module_output_name': 'token_embeddings', 'architecture': 'BertModel'})
  (1): Pooling({'embedding_dimension': 384, 'pooling_mode': 'mean', 'include_prompt': True})
  (2): Normalize({'module_input_name': 'sentence_embedding', 'module_output_name': 'sentence_embedding'})
)
```

## Usage

### Direct Usage (Sentence Transformers)

First install the Sentence Transformers library:

```bash
pip install -U sentence-transformers
```
Then you can load this model and run inference.
```python
from sentence_transformers import SentenceTransformer

# Download from the 🤗 Hub
model = SentenceTransformer("sentence_transformers_model_id")
# Run inference
sentences = [
    'Resume Focus: Analytics & SQL Skills: SQL, Pandas, Python, dbt, Agile, Team Collaboration Summary: BI & warehouse modeling specialist. Graduating 2026, prefers remote work. Projects: Warehouse schema optimization in PostgreSQL and dbt.',
    'Role: Software Engineering Intern (Backend) Company: CoreStack Context: internship, remote, Remote Required Skills: Python, SQL, Docker, REST API, PostgreSQL Preferred Skills: FastAPI, Redis Responsibilities: Develop API endpoints, database migrations, and automated tests. Description: Backend software engineering internship working on Python APIs and PostgreSQL.',
    'Role: Analytics Engineer (dbt / Snowflake) Company: WarehouseIO Context: full_time, remote, Remote Required Skills: SQL, dbt, Snowflake, Python Preferred Skills: Apache Airflow, Pandas Responsibilities: Model clean analytics tables in dbt and Snowflake. Description: Analytics engineering role building SQL transformations and data quality tests.',
]
embeddings = model.encode(sentences)
print(embeddings.shape)
# [3, 384]

# Get the similarity scores for the embeddings
similarities = model.similarity(embeddings, embeddings)
print(similarities)
# tensor([[1.0000, 0.3747, 0.6884],
#         [0.3747, 1.0000, 0.4754],
#         [0.6884, 0.4754, 1.0000]])
```

<!--
### Downstream Usage (Sentence Transformers)

You can finetune this model on your own dataset.

<details><summary>Click to expand</summary>

</details>
-->

<!--
### Out-of-Scope Use

*List how the model may foreseeably be misused and address what users ought not to do with the model.*
-->

<!--
## Bias, Risks and Limitations

*What are the known or foreseeable issues stemming from this model? You could also flag here known failure cases or weaknesses of the model.*
-->

<!--
### Recommendations

*What are recommendations with respect to the foreseeable issues? For example, filtering explicit content.*
-->

## Training Details

### Training Datasets

#### Unnamed Dataset

* Size: 240 training samples
* Columns: <code>sentence_0</code>, <code>sentence_1</code>, and <code>label</code>
* Approximate statistics based on the first 100 samples:
  |          | sentence_0                                                                          | sentence_1                                                                          | label                                                          |
  |:---------|:------------------------------------------------------------------------------------|:------------------------------------------------------------------------------------|:---------------------------------------------------------------|
  | type     | string                                                                              | string                                                                              | float                                                          |
  | modality | text                                                                                | text                                                                                |                                                                |
  | details  | <ul><li>min: 56 tokens</li><li>mean: 93.28 tokens</li><li>max: 147 tokens</li></ul> | <ul><li>min: 76 tokens</li><li>mean: 96.57 tokens</li><li>max: 120 tokens</li></ul> | <ul><li>min: 0.0</li><li>mean: 0.34</li><li>max: 1.0</li></ul> |
* Samples:
  | sentence_0                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   | sentence_1                                                                                                                                                                                                                                                                                                                                                                                                                                              | label                           |
  |:---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|:--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|:--------------------------------|
  | <code>Resume Focus: Senior Full-Stack Engineer (TypeScript & Python) Skills: TypeScript, React, Next.js, Node.js, Python, FastAPI, PostgreSQL, Tailwind CSS, Docker, Agile, Team Collaboration Summary: Full-stack engineer with 4 years building SaaS web apps with Next.js App Router and FastAPI. Graduating 2026, prefers remote work. Experience: Software Engineer at SaaSFlow (3 yrs): led React/Next.js frontend and FastAPI services. Projects: Multi-tenant SaaS workflow dashboard in Next.js, TypeScript, and PostgreSQL.</code> | <code>Role: Frontend Engineer (React / TypeScript) Company: DesignCraft Context: full_time, remote, Remote Required Skills: TypeScript, JavaScript, React, Next.js, Tailwind CSS Preferred Skills: GraphQL Responsibilities: Develop accessible UI components and state management in React and Next.js. Description: Frontend role building polished web dashboards with TypeScript and Tailwind CSS.</code>                                           | <code>0.6666666666666666</code> |
  | <code>Resume Focus: Platform & Kubernetes SRE Skills: Kubernetes, Docker, AWS, Terraform, Linux, CI/CD, Python, Go, Agile, Team Collaboration Summary: Site reliability engineer automating multi-region EKS clusters with Terraform and GitHub Actions. Graduating 2026, prefers remote work. Experience: SRE at CloudScale (3 yrs): managed AWS EKS, Terraform, and observability. Projects: Zero-downtime Kubernetes GitOps pipeline.</code>                                                                                              | <code>Role: Full-Stack Software Engineer (Next.js + FastAPI) Company: PilotWorks Context: full_time, hybrid, San Francisco, CA Required Skills: TypeScript, React, Next.js, Python, FastAPI, PostgreSQL Preferred Skills: Tailwind CSS, Docker Responsibilities: Build end-to-end SaaS features across Next.js App Router frontend and FastAPI backend. Description: Full-stack engineer owning TypeScript React UIs and Python/PostgreSQL APIs.</code> | <code>0.3333333333333333</code> |
  | <code>Resume Focus: Backend & Distributed Systems Skills: Python, Go, PostgreSQL, Docker, Kubernetes, Communication, Problem Solving Summary: Systems-minded developer building reliable storage and ingestion backends. Graduating 2026, prefers hybrid work. Projects: Distributed log shipper in Go with Docker Compose.</code>                                                                                                                                                                                                           | <code>Role: Site Reliability Engineer (Kubernetes & AWS) Company: InfraCloud Context: full_time, remote, Remote Required Skills: Kubernetes, Docker, AWS, Terraform, Linux, CI/CD Preferred Skills: Go, Python Responsibilities: Operate production Kubernetes clusters, Terraform IaC, and CI/CD pipelines on AWS. Description: SRE role focused on cloud reliability, containers, and infrastructure automation.</code>                               | <code>0.6666666666666666</code> |
* Loss: [<code>CosineSimilarityLoss</code>](https://sbert.net/docs/package_reference/sentence_transformer/losses.html#cosinesimilarityloss) with these parameters:
  ```json
  {
      "loss_fct": "torch.nn.modules.loss.MSELoss",
      "cos_score_transformation": "torch.nn.modules.linear.Identity"
  }
  ```

#### Unnamed Dataset

* Size: 132 training samples
* Columns: <code>sentence_0</code>, <code>sentence_1</code>, and <code>sentence_2</code>
* Approximate statistics based on the first 100 samples:
  |          | sentence_0                                                                          | sentence_1                                                                          | sentence_2                                                                          |
  |:---------|:------------------------------------------------------------------------------------|:------------------------------------------------------------------------------------|:------------------------------------------------------------------------------------|
  | type     | string                                                                              | string                                                                              | string                                                                              |
  | modality | text                                                                                | text                                                                                | text                                                                                |
  | details  | <ul><li>min: 56 tokens</li><li>mean: 96.32 tokens</li><li>max: 147 tokens</li></ul> | <ul><li>min: 76 tokens</li><li>mean: 96.47 tokens</li><li>max: 120 tokens</li></ul> | <ul><li>min: 84 tokens</li><li>mean: 98.56 tokens</li><li>max: 120 tokens</li></ul> |
* Samples:
  | sentence_0                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   | sentence_1                                                                                                                                                                                                                                                                                                                                                                                                                          | sentence_2                                                                                                                                                                                                                                                                                                                                                                                                                                              |
  |:---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|:------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|:--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
  | <code>Resume Focus: Cloud Backend Developer Skills: Go, Python, Docker, PostgreSQL, Linux, Agile, Team Collaboration Summary: Backend engineer focused on containerized Go and Python services. Graduating 2026, prefers remote work. Projects: Telemetry collector daemon in Go.</code>                                                                                                                                                                                                                                                     | <code>Role: Backend Engineer (Python / FastAPI) Company: ScaleAPI Context: full_time, remote, Remote Required Skills: Python, FastAPI, PostgreSQL, Redis, Docker, REST API Preferred Skills: Celery, AWS, SQLAlchemy Responsibilities: Architect high-throughput REST APIs in FastAPI backed by PostgreSQL and Redis. Description: Backend engineering role building distributed Python microservices and async task queues.</code> | <code>Role: Full-Stack Software Engineer (Next.js + FastAPI) Company: PilotWorks Context: full_time, hybrid, San Francisco, CA Required Skills: TypeScript, React, Next.js, Python, FastAPI, PostgreSQL Preferred Skills: Tailwind CSS, Docker Responsibilities: Build end-to-end SaaS features across Next.js App Router frontend and FastAPI backend. Description: Full-stack engineer owning TypeScript React UIs and Python/PostgreSQL APIs.</code> |
  | <code>Resume Focus: Backend & Distributed Systems Skills: Python, Go, PostgreSQL, Docker, Kubernetes, Agile, Team Collaboration Summary: Systems-minded developer building reliable storage and ingestion backends. Graduating 2026, prefers remote work. Projects: Distributed log shipper in Go with Docker Compose.</code>                                                                                                                                                                                                                | <code>Role: Site Reliability Engineer (Kubernetes & AWS) Company: InfraCloud Context: full_time, remote, Remote Required Skills: Kubernetes, Docker, AWS, Terraform, Linux, CI/CD Preferred Skills: Go, Python Responsibilities: Operate production Kubernetes clusters, Terraform IaC, and CI/CD pipelines on AWS. Description: SRE role focused on cloud reliability, containers, and infrastructure automation.</code>           | <code>Role: Senior Machine Learning Platform Engineer Company: DeepScale Context: full_time, hybrid, San Francisco, CA Required Skills: Python, PyTorch, Machine Learning, Kubernetes, Docker, AWS Preferred Skills: Natural Language Processing, FastAPI Responsibilities: Scale distributed PyTorch training and GPU inference clusters on Kubernetes. Description: 5+ years experience required in ML systems, PyTorch, and Kubernetes.</code>       |
  | <code>Resume Focus: AI/ML Research & NLP Intern Skills: Python, PyTorch, Machine Learning, Natural Language Processing, spaCy, Transformers, SQL, Agile, Team Collaboration Summary: CS undergraduate focused on LLM fine-tuning, bi-encoder retrieval, and PyTorch model training. Graduating 2026, prefers remote work. Experience: AI Research Intern at LabX: trained HuggingFace classifiers and evaluated MRR and nDCG. Projects: Built semantic resume-job ranker using Sentence Transformers and contrastive loss in PyTorch.</code> | <code>Role: Analytics Engineer (dbt / Snowflake) Company: WarehouseIO Context: full_time, remote, Remote Required Skills: SQL, dbt, Snowflake, Python Preferred Skills: Apache Airflow, Pandas Responsibilities: Model clean analytics tables in dbt and Snowflake. Description: Analytics engineering role building SQL transformations and data quality tests.</code>                                                             | <code>Role: Senior Machine Learning Platform Engineer Company: DeepScale Context: full_time, hybrid, San Francisco, CA Required Skills: Python, PyTorch, Machine Learning, Kubernetes, Docker, AWS Preferred Skills: Natural Language Processing, FastAPI Responsibilities: Scale distributed PyTorch training and GPU inference clusters on Kubernetes. Description: 5+ years experience required in ML systems, PyTorch, and Kubernetes.</code>       |
* Loss: [<code>MultipleNegativesRankingLoss</code>](https://sbert.net/docs/package_reference/sentence_transformer/losses.html#multiplenegativesrankingloss) with these parameters:
  ```json
  {
      "scale": 20.0,
      "similarity_fct": "cos_sim",
      "gather_across_devices": false,
      "directions": [
          "query_to_doc"
      ],
      "partition_mode": "joint",
      "hardness_mode": null,
      "hardness_strength": 0.0
  }
  ```

### Training Hyperparameters
#### Non-Default Hyperparameters

- `per_device_train_batch_size`: 16
- `num_train_epochs`: 2
- `disable_tqdm`: True
- `per_device_eval_batch_size`: 16
- `multi_dataset_batch_sampler`: round_robin

#### All Hyperparameters
<details><summary>Click to expand</summary>

- `per_device_train_batch_size`: 16
- `num_train_epochs`: 2
- `max_steps`: -1
- `learning_rate`: 5e-05
- `lr_scheduler_type`: linear
- `lr_scheduler_kwargs`: None
- `warmup_steps`: 0
- `optim`: adamw_torch_fused
- `optim_args`: None
- `weight_decay`: 0.0
- `adam_beta1`: 0.9
- `adam_beta2`: 0.999
- `adam_epsilon`: 1e-08
- `optim_target_modules`: None
- `gradient_accumulation_steps`: 1
- `average_tokens_across_devices`: True
- `max_grad_norm`: 1
- `label_smoothing_factor`: 0.0
- `bf16`: False
- `fp16`: False
- `bf16_full_eval`: False
- `fp16_full_eval`: False
- `tf32`: None
- `activation_checkpointing`: False
- `activation_checkpointing_kwargs`: None
- `gradient_checkpointing`: False
- `gradient_checkpointing_kwargs`: None
- `torch_compile`: False
- `torch_compile_backend`: None
- `torch_compile_mode`: None
- `use_liger_kernel`: False
- `liger_kernel_config`: None
- `use_cache`: False
- `neftune_noise_alpha`: None
- `torch_empty_cache_steps`: None
- `auto_find_batch_size`: False
- `log_on_each_node`: True
- `logging_nan_inf_filter`: True
- `include_num_input_tokens_seen`: no
- `log_level`: passive
- `log_level_replica`: warning
- `disable_tqdm`: True
- `project`: huggingface
- `trackio_space_id`: None
- `trackio_bucket_id`: None
- `trackio_static_space_id`: None
- `per_device_eval_batch_size`: 16
- `prediction_loss_only`: True
- `eval_on_start`: False
- `eval_do_concat_batches`: True
- `eval_use_gather_object`: False
- `eval_accumulation_steps`: None
- `include_for_metrics`: []
- `batch_eval_metrics`: False
- `save_only_model`: False
- `save_on_each_node`: False
- `enable_jit_checkpoint`: False
- `push_to_hub`: False
- `hub_private_repo`: None
- `hub_model_id`: None
- `hub_strategy`: every_save
- `hub_always_push`: False
- `hub_revision`: None
- `load_best_model_at_end`: False
- `ignore_data_skip`: False
- `restore_callback_states_from_checkpoint`: False
- `full_determinism`: False
- `seed`: 42
- `data_seed`: None
- `use_cpu`: False
- `accelerator_config`: {'split_batches': False, 'dispatch_batches': None, 'even_batches': True, 'use_seedable_sampler': True, 'non_blocking': False, 'gradient_accumulation_kwargs': None}
- `parallelism_config`: None
- `dataloader_drop_last`: False
- `dataloader_num_workers`: 0
- `dataloader_pin_memory`: True
- `dataloader_persistent_workers`: False
- `dataloader_prefetch_factor`: None
- `dataloader_multiprocessing_context`: None
- `dataloader_in_order`: True
- `remove_unused_columns`: True
- `label_names`: None
- `train_sampling_strategy`: random
- `length_column_name`: length
- `ddp_find_unused_parameters`: None
- `ddp_bucket_cap_mb`: None
- `ddp_broadcast_buffers`: False
- `ddp_static_graph`: None
- `ddp_backend`: None
- `ddp_timeout`: 1800
- `fsdp`: None
- `fsdp_config`: None
- `deepspeed`: None
- `debug`: []
- `skip_memory_metrics`: True
- `do_predict`: False
- `resume_from_checkpoint`: None
- `local_rank`: -1
- `prompts`: None
- `batch_sampler`: batch_sampler
- `multi_dataset_batch_sampler`: round_robin
- `router_mapping`: {}
- `learning_rate_mapping`: {}
- `warmup_ratio`: None

</details>

### Training Time
- **Training**: 3.2 minutes

### Framework Versions
- Python: 3.13.7
- Sentence Transformers: 6.3.0
- Transformers: 5.27.1
- PyTorch: 2.16.0+cpu
- Accelerate: 1.16.0
- Datasets: 5.2.0
- Tokenizers: 0.23.3

## Additional Resources

- [Training and Finetuning Embedding Models with Sentence Transformers](https://huggingface.co/blog/train-sentence-transformers): the end-to-end guide for training or finetuning Sentence Transformer models.
- [Introduction to Matryoshka Embedding Models](https://huggingface.co/blog/matryoshka): variable-size embeddings that can be truncated with minimal quality loss.
- [Binary and Scalar Embedding Quantization for Significantly Faster & Cheaper Retrieval](https://huggingface.co/blog/embedding-quantization): post-training compression of embedding vectors.
- [Multimodal Embedding & Reranker Models with Sentence Transformers](https://huggingface.co/blog/multimodal-sentence-transformers): use text, image, audio, and video models through the same API.
- [Training and Finetuning Multimodal Embedding & Reranker Models with Sentence Transformers](https://huggingface.co/blog/train-multimodal-sentence-transformers): train multimodal embedding models, with a Visual Document Retrieval walkthrough.

## Citation

### BibTeX

#### Sentence Transformers
```bibtex
@inproceedings{reimers-2019-sentence-bert,
    title = "Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks",
    author = "Reimers, Nils and Gurevych, Iryna",
    booktitle = "Proceedings of the 2019 Conference on Empirical Methods in Natural Language Processing",
    month = "11",
    year = "2019",
    publisher = "Association for Computational Linguistics",
    url = "https://arxiv.org/abs/1908.10084",
}
```

#### MultipleNegativesRankingLoss
```bibtex
@misc{oord2019representationlearningcontrastivepredictive,
      title={Representation Learning with Contrastive Predictive Coding},
      author={Aaron van den Oord and Yazhe Li and Oriol Vinyals},
      year={2019},
      eprint={1807.03748},
      archivePrefix={arXiv},
      primaryClass={cs.LG},
      url={https://arxiv.org/abs/1807.03748},
}
```

<!--
## Glossary

*Clearly define terms in order to be accessible across audiences.*
-->

<!--
## Model Card Authors

*Lists the people who create the model card, providing recognition and accountability for the detailed work that goes into its construction.*
-->

<!--
## Model Card Contact

*Provides a way for people who have updates to the Model Card, suggestions, or questions, to contact the Model Card authors.*
-->