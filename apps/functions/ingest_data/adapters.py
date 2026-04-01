"""Config-driven adapters for building text documents from source DynamoDB tables and CodeCommit repos."""

import json
import logging
import os

import boto3

logger = logging.getLogger(__name__)

dynamodb = boto3.resource("dynamodb")
codecommit = boto3.client("codecommit")

# Large files are chunked at this character limit to stay within Titan embedding limits
CHUNK_SIZE = 6000
CHUNK_OVERLAP = 500

# File extensions to index from repos
INDEXABLE_EXTENSIONS = {
    ".py", ".ts", ".tsx", ".js", ".jsx",
    ".md", ".yml", ".yaml", ".css",
    ".sh", ".toml", ".cfg", ".json",
    ".html",
}

# Directories and patterns to skip entirely
EXCLUDE_DIRS = {
    "node_modules", ".venv", "__pycache__", ".git", "dist",
    "cdk.out", ".pytest_cache", "coverage", "playwright-report",
    "test-results", "layers", "generated", ".next", ".cache",
}

# File patterns to skip (test files excluded from indexing)
EXCLUDE_FILE_PATTERNS = {
    "package-lock.json", "uv.lock", "pnpm-lock.yaml", "yarn.lock",
}

# Test directory/file patterns to exclude
TEST_PATTERNS = {"test_", "tests/", "__tests__/", ".test.", ".spec.", "e2e/", "conftest.py"}

# High-importance files get a boost in search results
HIGH_IMPORTANCE_FILES = {"CLAUDE.md", "README.md", "CHANGELOG.md", "RUNBOOK.md", "CONTRIBUTING.md"}
MEDIUM_IMPORTANCE_PATTERNS = {"config.json", "pyproject.toml", "package.json", "agent.py", "handler.py", "App.tsx"}


def _get_file_importance(file_path: str) -> str:
    """Classify file importance for search weighting."""
    basename = os.path.basename(file_path)
    if basename in HIGH_IMPORTANCE_FILES:
        return "high"
    if basename in MEDIUM_IMPORTANCE_PATTERNS:
        return "medium"
    return "standard"


def _get_file_type(file_path: str) -> str:
    """Classify file into a searchable type category."""
    ext = os.path.splitext(file_path)[1].lower()
    if ext in (".md",):
        return "documentation"
    if ext in (".py",):
        return "python"
    if ext in (".ts", ".tsx", ".js", ".jsx"):
        return "frontend"
    if ext in (".yml", ".yaml"):
        return "config"
    if ext in (".json", ".toml", ".cfg"):
        return "config"
    if ext in (".css",):
        return "style"
    if ext in (".sh",):
        return "script"
    if ext in (".html",):
        return "html"
    return "other"


def _is_test_file(file_path: str) -> bool:
    """Check if a file is a test file."""
    return any(pattern in file_path for pattern in TEST_PATTERNS)


def _should_exclude_path(file_path: str) -> bool:
    """Check if a path should be excluded from indexing."""
    parts = file_path.split("/")
    for part in parts:
        if part in EXCLUDE_DIRS:
            return True
    basename = os.path.basename(file_path)
    if basename in EXCLUDE_FILE_PATTERNS:
        return True
    if basename.startswith(".") and basename not in (".env.example",):
        return True
    return False


def _list_repo_files(repo_name: str, folder_path: str = "/") -> list[str]:
    """Recursively list all files in a CodeCommit repository."""
    file_paths: list[str] = []
    try:
        response = codecommit.get_folder(repositoryName=repo_name, folderPath=folder_path)
    except Exception as e:
        logger.warning("Could not list folder %s in %s: %s", folder_path, repo_name, e)
        return file_paths

    for f in response.get("files", []):
        file_paths.append(f["absolutePath"])

    for sub in response.get("subFolders", []):
        sub_path = sub["absolutePath"]
        # Skip excluded directories early
        dir_name = os.path.basename(sub_path)
        if dir_name in EXCLUDE_DIRS:
            continue
        file_paths.extend(_list_repo_files(repo_name, sub_path))

    return file_paths


def build_documents(source_id: str, tables_config: list[dict], last_ingested_at: int) -> list[dict]:
    """Build text documents from source tables based on config.

    Each table config specifies:
    - tableName: DynamoDB table to read
    - fields: Fields to include in the text document
    - timeField (optional): Field for incremental filtering
    - singleton (optional): If true, treat as a single-row config table
    """
    documents: list[dict] = []

    for table_cfg in tables_config:
        table_name = table_cfg.get("tableName")
        if not table_name:
            logger.warning("Skipping table config missing 'tableName': %s", table_cfg)
            continue

        fields = table_cfg.get("fields", [])
        time_field = table_cfg.get("timeField")
        is_singleton = table_cfg.get("singleton", False)

        try:
            table = dynamodb.Table(table_name)
            response = table.scan(Limit=500)
            items = response.get("Items", [])

            # Paginate for completeness
            while response.get("LastEvaluatedKey"):
                response = table.scan(
                    Limit=500,
                    ExclusiveStartKey=response["LastEvaluatedKey"],
                )
                items.extend(response.get("Items", []))
        except Exception as e:
            logger.warning("Could not read %s: %s", table_name, e)
            continue

        for item in items:
            # Incremental: skip items older than last ingestion
            if time_field and not is_singleton:
                item_time = item.get(time_field, 0)
                if isinstance(item_time, str):
                    try:
                        item_time = int(item_time)
                    except ValueError:
                        item_time = 0
                if item_time <= last_ingested_at:
                    continue

            # Build text representation from configured fields
            text_parts = [f"Source: {source_id}", f"Table: {table_name}"]
            metadata: dict[str, str] = {"sourceId": source_id, "tableName": table_name}

            for field in fields:
                value = item.get(field)
                if value is not None:
                    if isinstance(value, (dict, list)):
                        text_parts.append(f"{field}: {json.dumps(value)}")
                    else:
                        text_parts.append(f"{field}: {value}")
                    metadata[field] = str(value)[:200]

            text = "\n".join(text_parts)
            documents.append({
                "text": text,
                "metadata": metadata,
                "tableName": table_name,
            })

    return documents


def _chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Split text into overlapping chunks for embedding."""
    if len(text) <= chunk_size:
        return [text]
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start = end - overlap
    return chunks


def _build_doc_from_content(
    source_id: str, repo_name: str, file_path: str, content: str,
) -> list[dict]:
    """Build chunked documents from file content with importance metadata."""
    if not content.strip():
        return []

    importance = _get_file_importance(file_path)
    file_type = _get_file_type(file_path)

    chunks = _chunk_text(content)
    documents = []
    for i, chunk in enumerate(chunks):
        header = f"Source: {source_id}\nRepository: {repo_name}\nFile: {file_path}"
        if len(chunks) > 1:
            header += f"\nChunk: {i + 1}/{len(chunks)}"

        text = f"{header}\n\n{chunk}"
        metadata = {
            "sourceId": source_id,
            "repository": repo_name,
            "filePath": file_path,
            "sourceType": "repo-file",
            "importance": importance,
            "fileType": file_type,
        }
        if len(chunks) > 1:
            metadata["chunk"] = f"{i + 1}/{len(chunks)}"

        documents.append({
            "text": text,
            "metadata": metadata,
            "tableName": f"repo:{repo_name}/{file_path}",
        })

    return documents


def build_repo_documents(source_id: str, repo_name: str, file_paths: list[str]) -> list[dict]:
    """Fetch specific files from a CodeCommit repository and build text documents.

    Each file is fetched via GetFile, chunked if large, and returned as documents
    with source metadata. Files are always fully re-ingested (no incremental).
    """
    documents: list[dict] = []

    for file_path in file_paths:
        try:
            response = codecommit.get_file(repositoryName=repo_name, filePath=file_path)
            content = response["fileContent"].decode("utf-8", errors="replace")
        except codecommit.exceptions.FileDoesNotExistException:
            logger.warning("File %s not found in repo %s", file_path, repo_name)
            continue
        except Exception as e:
            logger.warning("Could not fetch %s from %s: %s", file_path, repo_name, e)
            continue

        documents.extend(_build_doc_from_content(source_id, repo_name, file_path, content))

    logger.info("Built %d documents from %s repo files", len(documents), repo_name)
    return documents


def build_full_repo_documents(source_id: str, repo_name: str) -> list[dict]:
    """Index an entire CodeCommit repository — all source files, excluding tests and generated code.

    Walks the repo tree via GetFolder, filters by extension and exclusion rules,
    fetches each file, and chunks with importance/fileType metadata for weighted search.
    """
    documents: list[dict] = []

    # List all files in the repo
    all_files = _list_repo_files(repo_name)
    logger.info("Found %d files in repo %s", len(all_files), repo_name)

    # Filter to indexable files
    indexable = []
    for fp in all_files:
        if _should_exclude_path(fp):
            continue
        ext = os.path.splitext(fp)[1].lower()
        basename = os.path.basename(fp)
        # Allow known config files without extensions
        if ext not in INDEXABLE_EXTENSIONS and basename not in ("Dockerfile", ".env.example"):
            continue
        if _is_test_file(fp):
            continue
        indexable.append(fp)

    logger.info("Indexing %d files from %s (excluded %d)", len(indexable), repo_name, len(all_files) - len(indexable))

    # Fetch and chunk each file
    for file_path in indexable:
        try:
            response = codecommit.get_file(repositoryName=repo_name, filePath=file_path)
            content = response["fileContent"].decode("utf-8", errors="replace")
        except Exception as e:
            logger.warning("Could not fetch %s from %s: %s", file_path, repo_name, e)
            continue

        documents.extend(_build_doc_from_content(source_id, repo_name, file_path, content))

    logger.info("Built %d documents from full repo %s", len(documents), repo_name)
    return documents
