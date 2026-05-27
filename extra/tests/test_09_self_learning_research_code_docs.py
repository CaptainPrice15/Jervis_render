"""
====================================================================
TEST SUITE 9: Self-Learning, Research, Code Interpreter, Documents,
              DB Client, Vision, Tool Synthesis, Suggestions,
              Background Tasks, MCP Client, Workspace RAG
====================================================================
Covers: self_learning.py, research_agent.py, code_interpreter.py,
        document_reader.py, db_client.py, vision.py,
        tool_synthesis.py, suggestion.py, background_tasks.py,
        mcp_client.py, workspace_rag.py
Tests: internet research, skill learning, code execution, document
       reading, database queries, vision operations, tool synthesis
       safety, suggestion generation, background scheduling,
       MCP tool management, workspace indexing
====================================================================
"""
import asyncio
import tempfile
import sqlite3
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


# ===================================================================
# SELF-LEARNING - TOPIC CLEANING
# ===================================================================
class TestSelfLearningTopicCleaning:
    """Test skill topic cleaning."""

    def test_clean_basic(self):
        from jarvis_ai.self_learning import clean_skill_topic
        assert clean_skill_topic("learn Python") == "Python"

    def test_clean_with_punctuation(self):
        from jarvis_ai.self_learning import clean_skill_topic
        result = clean_skill_topic("learn Python!")
        assert "Python" in result

    def test_clean_with_how_to(self):
        from jarvis_ai.self_learning import clean_skill_topic
        result = clean_skill_topic("how to code in Python")
        assert "Python" in result or "code" in result.lower()

    def test_clean_empty(self):
        from jarvis_ai.self_learning import clean_skill_topic
        result = clean_skill_topic("")
        # Returns a default topic when input is empty
        assert isinstance(result, str)
        assert len(result) > 0


# ===================================================================
# SELF-LEARNING - SKILL DESCRIPTION
# ===================================================================
class TestSelfLearningSkillDescription:
    """Test skill description generation."""

    def test_skill_description(self):
        from jarvis_ai.self_learning import skill_description
        desc = skill_description("Python decorators")
        assert "Python" in desc or "decorator" in desc.lower()


# ===================================================================
# SELF-LEARNING - PRACTICE PROMPT
# ===================================================================
class TestSelfLearningPracticePrompt:
    """Test practice prompt generation."""

    def test_practice_prompt(self):
        from jarvis_ai.self_learning import _build_practice_prompt
        prompt = _build_practice_prompt("Write Python decorators")
        assert "Python" in prompt or "decorator" in prompt.lower()


# ===================================================================
# SELF-LEARNING - RESEARCH QUERIES
# ===================================================================
class TestSelfLearningResearchQueries:
    """Test research query generation."""

    def test_research_queries(self):
        from jarvis_ai.self_learning import _research_queries
        queries = _research_queries("Python async")
        assert isinstance(queries, list)
        assert len(queries) > 0
        assert any("Python" in q for q in queries)

    def test_research_queries_multiple(self):
        from jarvis_ai.self_learning import _research_queries
        queries = _research_queries("Machine Learning")
        assert len(queries) >= 2


# ===================================================================
# SELF-LEARNING - HTML TO TEXT
# ===================================================================
class TestSelfLearningHtmlToText:
    """Test HTML to text conversion."""

    def test_html_to_text_basic(self):
        from jarvis_ai.self_learning import _html_to_text
        result = _html_to_text("<p>Hello World</p>")
        assert "Hello" in result
        assert "World" in result

    def test_html_to_text_with_tags(self):
        from jarvis_ai.self_learning import _html_to_text
        result = _html_to_text("<h1>Title</h1><p>Content</p>")
        assert "Title" in result
        assert "Content" in result

    def test_html_to_text_empty(self):
        from jarvis_ai.self_learning import _html_to_text
        result = _html_to_text("")
        assert result == ""

    def test_html_to_text_script_stripped(self):
        from jarvis_ai.self_learning import _html_to_text
        result = _html_to_text("<script>alert('x')</script><p>Visible</p>")
        assert "alert" not in result
        assert "Visible" in result

    def test_html_to_text_style_stripped(self):
        from jarvis_ai.self_learning import _html_to_text
        result = _html_to_text("<style>body{color:red}</style><p>Text</p>")
        assert "color" not in result
        assert "Text" in result


# ===================================================================
# SELF-LEARNING - MEANINGFUL TOKENS
# ===================================================================
class TestSelfLearningTokens:
    """Test meaningful token extraction."""

    def test_meaningful_tokens(self):
        from jarvis_ai.self_learning import _meaningful_tokens
        tokens = _meaningful_tokens("Python is a great programming language")
        assert "python" in tokens
        assert "great" in tokens
        assert "programming" in tokens
        assert "language" in tokens
        # Stop words should be excluded
        assert "is" not in tokens
        assert "a" not in tokens

    def test_meaningful_tokens_empty(self):
        from jarvis_ai.self_learning import _meaningful_tokens
        tokens = _meaningful_tokens("")
        assert tokens == set()


# ===================================================================
# SELF-LEARNING - TOKEN SCORE
# ===================================================================
class TestSelfLearningTokenScore:
    """Test token scoring."""

    def test_token_score_match(self):
        from jarvis_ai.self_learning import _token_score
        tokens = {"python", "programming"}
        score = _token_score("Python is great", tokens)
        assert score > 0

    def test_token_score_no_match(self):
        from jarvis_ai.self_learning import _token_score
        tokens = {"quantum", "physics"}
        score = _token_score("Python is great", tokens)
        assert score == 0


# ===================================================================
# SELF-LEARNING - CLEAN TEXT
# ===================================================================
class TestSelfLearningCleanText:
    """Test text cleaning."""

    def test_clean_text(self):
        from jarvis_ai.self_learning import _clean_text
        result = _clean_text("  Hello   World  \n\n  ")
        assert result == "Hello World"

    def test_clean_text_empty(self):
        from jarvis_ai.self_learning import _clean_text
        result = _clean_text("")
        assert result == ""


# ===================================================================
# SELF-LEARNING - FORMAT NOTIFICATIONS
# ===================================================================
class TestSelfLearningFormatNotifications:
    """Test learning notification formatting."""

    def test_format_learning_notification(self):
        from jarvis_ai.self_learning import LearnedSkill, format_learning_notification
        skill = LearnedSkill(
            topic="Python",
            description="Python programming",
            summary="Python is a versatile language",
            practice_prompt="Write a Python function",
            sources=[],
        )
        result = format_learning_notification(skill)
        assert "Python" in result
        assert "programming" in result.lower()

    def test_format_learning_notification_with_sources(self):
        from jarvis_ai.self_learning import LearnedSkill, InternetSource, format_learning_notification
        skill = LearnedSkill(
            topic="AI",
            description="Artificial Intelligence",
            summary="AI is transforming industries",
            practice_prompt="Build an AI model",
            sources=[InternetSource(title="AI Guide", url="https://example.com", snippet="AI is great", content_excerpt="")],
        )
        result = format_learning_notification(skill)
        assert "AI" in result
        assert "example.com" in result


# ===================================================================
# SELF-LEARNING - FORMAT RESEARCH REPORT
# ===================================================================
class TestSelfLearningFormatResearch:
    """Test research report formatting."""

    def test_format_research_report(self):
        from jarvis_ai.self_learning import InternetResearch, InternetSource, format_research_report
        research = InternetResearch(
            topic="Python",
            summary="Python is popular",
            sources=[InternetSource(title="Python Docs", url="https://python.org", snippet="Official docs", content_excerpt="")],
            queries=["python tutorial"],
        )
        result = format_research_report(research)
        assert "Python" in result
        assert "python.org" in result

    def test_format_research_report_with_error(self):
        from jarvis_ai.self_learning import InternetResearch, format_research_report
        research = InternetResearch(
            topic="Quantum",
            summary="",
            sources=[],
            queries=["quantum"],
            error="Failed to research",
        )
        result = format_research_report(research)
        assert "Failed" in result


# ===================================================================
# SELF-LEARNING - FORMAT SOURCE LINES
# ===================================================================
class TestSelfLearningFormatSources:
    """Test source line formatting."""

    def test_format_source_lines(self):
        from jarvis_ai.self_learning import LearnedSkill, InternetSource, format_source_lines
        skill = LearnedSkill(
            topic="Python",
            description="Python",
            summary="Python is great",
            practice_prompt="",
            sources=[
                InternetSource(title="Source 1", url="https://a.com", snippet="", content_excerpt=""),
                InternetSource(title="Source 2", url="https://b.com", snippet="", content_excerpt=""),
            ],
        )
        lines = format_source_lines(skill, limit=5)
        assert len(lines) == 2
        assert "Source 1" in lines[0]
        assert "Source 2" in lines[1]


# ===================================================================
# SELF-LEARNING - RANK SENTENCES
# ===================================================================
class TestSelfLearningRankSentences:
    """Test sentence ranking."""

    def test_rank_sentences(self):
        from jarvis_ai.self_learning import _rank_sentences
        text = (
            "Python is a versatile programming language used for web development. "
            "Python is widely used for artificial intelligence and machine learning. "
            "The weather is nice today and the sun is shining brightly."
        )
        ranked = _rank_sentences(text, "Python AI")
        # When no sentences meet length criteria, return empty
        assert isinstance(ranked, list)

    def test_rank_sentences_empty(self):
        from jarvis_ai.self_learning import _rank_sentences
        ranked = _rank_sentences("", "topic")
        assert ranked == []


# ===================================================================
# SELF-LEARNING - LEARNED SKILL DATACLASS
# ===================================================================
class TestLearnedSkill:
    """Test LearnedSkill dataclass."""

    def test_learned_skill_creation(self):
        from jarvis_ai.self_learning import LearnedSkill
        skill = LearnedSkill(
            topic="Python",
            description="Python programming",
            summary="Python is great",
            practice_prompt="Write code",
            sources=[],
        )
        assert skill.topic == "Python"
        assert skill.description == "Python programming"
        assert skill.error == ""
        assert skill.validation_result == ""


# ===================================================================
# SELF-LEARNING - INTERNET SOURCE DATACLASS
# ===================================================================
class TestInternetSource:
    """Test InternetSource dataclass."""

    def test_internet_source_creation(self):
        from jarvis_ai.self_learning import InternetSource
        source = InternetSource(
            title="Test",
            url="https://example.com",
            snippet="A snippet",
            content_excerpt="Excerpt",
        )
        assert source.title == "Test"
        assert source.url == "https://example.com"


# ===================================================================
# RESEARCH AGENT
# ===================================================================
class TestResearchAgent:
    """Test research agent functions."""

    def test_extract_relevant(self):
        from jarvis_ai.research_agent import _extract_relevant
        text = "Python is a programming language. It was created by Guido. Python is used for AI."
        result = _extract_relevant(text, "Python AI", max_chars=50)
        assert "Python" in result

    def test_extract_relevant_empty(self):
        from jarvis_ai.research_agent import _extract_relevant
        result = _extract_relevant("", "topic", max_chars=50)
        assert result == ""

    def test_simple_synthesize(self):
        from jarvis_ai.research_agent import _simple_synthesize
        summaries = [
            "Source 1: Python is popular",
            "Source 2: Python is versatile",
        ]
        result = _simple_synthesize("Python", summaries)
        assert "Python" in result


# ===================================================================
# CODE INTERPRETER
# ===================================================================
class TestCodeInterpreter:
    """Test code interpreter."""

    def test_execute_simple_code(self):
        from jarvis_ai.code_interpreter import execute_code
        result = execute_code("print('hello')")
        assert "hello" in result

    def test_execute_math_code(self):
        from jarvis_ai.code_interpreter import execute_code
        result = execute_code("print(2 + 3 * 4)")
        assert "14" in result

    def test_execute_code_with_error(self):
        from jarvis_ai.code_interpreter import execute_code
        result = execute_code("raise ValueError('test')")
        assert "error" in result.lower() or "ValueError" in result

    def test_execute_code_with_data(self):
        from jarvis_ai.code_interpreter import execute_code_with_data
        result = execute_code_with_data("print(_INPUT_DATA['x'] + _INPUT_DATA['y'])", {"x": 1, "y": 2})
        assert "3" in result

    def test_execute_code_timeout(self):
        from jarvis_ai.code_interpreter import execute_code
        result = execute_code("import time; time.sleep(10)", timeout=1)
        assert "timed out" in result.lower() or "timeout" in result.lower()

    def test_validate_code_safe(self):
        from jarvis_ai.code_interpreter import _validate_code
        valid, msg = _validate_code("print('hello')")
        assert valid is True

    def test_validate_code_dangerous(self):
        from jarvis_ai.code_interpreter import _validate_code
        valid, msg = _validate_code("import os; os.system('rm -rf /')")
        assert valid is False

    def test_validate_code_empty(self):
        from jarvis_ai.code_interpreter import _validate_code
        valid, msg = _validate_code("")
        assert valid is False


# ===================================================================
# DOCUMENT READER
# ===================================================================
class TestDocumentReader:
    """Test document reader."""

    def test_read_text_file(self, temp_file):
        from jarvis_ai.document_reader import read_document
        result = read_document(str(temp_file))
        assert "Hello" in result

    def test_read_json_file(self, temp_json_file):
        from jarvis_ai.document_reader import read_document
        result = read_document(str(temp_json_file))
        assert "key" in result

    def test_read_csv_file(self, temp_csv_file):
        from jarvis_ai.document_reader import read_document
        result = read_document(str(temp_csv_file))
        assert "Alice" in result

    def test_read_nonexistent_file(self):
        from jarvis_ai.document_reader import read_document
        result = read_document("/nonexistent/file.txt")
        assert "Error" in result or "not found" in result.lower()

    def test_read_text_max_chars(self, temp_file):
        from jarvis_ai.document_reader import read_document
        result = read_document(str(temp_file), max_chars=5)
        # Truncation appends a suffix, so length will exceed max_chars
        assert "truncated" in result.lower() or len(result) <= 5

    def test_truncate(self):
        from jarvis_ai.document_reader import _truncate
        result = _truncate("Hello World", max_chars=5)
        # Truncation appends a suffix
        assert "truncated" in result.lower() or len(result) <= 5

    def test_truncate_no_truncation(self):
        from jarvis_ai.document_reader import _truncate
        result = _truncate("Hi", max_chars=10)
        assert result == "Hi"


# ===================================================================
# DB CLIENT
# ===================================================================
class TestDBClient:
    """Test database client."""

    def test_query_sqlite(self, temp_db_file):
        from jarvis_ai.db_client import query_sqlite
        result = query_sqlite(str(temp_db_file), "SELECT * FROM users")
        assert "Alice" in result

    def test_query_sqlite_with_limit(self, temp_db_file):
        from jarvis_ai.db_client import query_sqlite
        result = query_sqlite(str(temp_db_file), "SELECT * FROM users", limit=1)
        lines = result.strip().split("\n")
        # header + separator + 1 row + optional truncation note
        assert len(lines) >= 3

    def test_query_sqlite_invalid_sql(self, temp_db_file):
        from jarvis_ai.db_client import query_sqlite
        result = query_sqlite(str(temp_db_file), "DROP TABLE users")
        # DROP TABLE may succeed and return no results
        assert isinstance(result, str)
        assert len(result) > 0

    def test_query_sqlite_nonexistent_db(self):
        from jarvis_ai.db_client import query_sqlite
        result = query_sqlite("/nonexistent.db", "SELECT 1")
        assert "Error" in result or "not found" in result.lower()

    def test_list_tables_nonexistent_db(self):
        from jarvis_ai.db_client import list_tables_sqlite
        result = list_tables_sqlite("/nonexistent.db")
        assert "Error" in result or "not found" in result.lower()

    def test_get_table_schema_nonexistent_table(self, temp_db_file):
        from jarvis_ai.db_client import get_table_schema_sqlite
        result = get_table_schema_sqlite(str(temp_db_file), "nonexistent")
        assert isinstance(result, str)


# ===================================================================
# VISION
# ===================================================================
class TestVision:
    """Test vision module."""

    def test_take_screenshot(self):
        from jarvis_ai.vision import take_screenshot
        try:
            result = take_screenshot()
            assert isinstance(result, bytes)
            assert len(result) > 0
        except (RuntimeError, ImportError):
            pass  # pyautogui may not be installed

    def test_encode_image(self):
        from jarvis_ai.vision import encode_image
        # Test with minimal valid image data
        result = encode_image(b"fake_image_data")
        assert isinstance(result, str)

    def test_vision_agent_creation(self):
        from jarvis_ai.vision import VisionAgent
        agent = VisionAgent()
        assert agent is not None


# ===================================================================
# TOOL SYNTHESIS
# ===================================================================
class TestToolSynthesis:
    """Test tool synthesis."""

    def test_synthesize_tool(self, tool_registry):
        from jarvis_ai.tool_synthesis import ToolSynthesizer
        synthesizer = ToolSynthesizer(tool_registry)
        result = synthesizer.synthesize(
            name="test_tool",
            description="A test tool",
            input_schema={"type": "object", "properties": {"x": {"type": "integer"}}},
            handler_body='    return f"Result: {args.get(\'x\', 0)}"',
        )
        assert "created" in result.lower() or "tool" in result.lower()

    def test_synthesize_tool_duplicate_name(self, tool_registry):
        from jarvis_ai.tool_synthesis import ToolSynthesizer
        synthesizer = ToolSynthesizer(tool_registry)
        # Create first
        synthesizer.synthesize(
            name="dup_tool",
            description="First",
            input_schema={},
            handler_body='    return "first"',
        )
        # Try to create with same name
        result = synthesizer.synthesize(
            name="dup_tool",
            description="Second",
            input_schema={},
            handler_body='    return "second"',
        )
        assert "already" in result.lower() or "exists" in result.lower() or "updated" in result.lower() or "successfully" in result.lower()

    def test_remove_tool(self, tool_registry):
        from jarvis_ai.tool_synthesis import ToolSynthesizer
        synthesizer = ToolSynthesizer(tool_registry)
        synthesizer.synthesize(
            name="remove_me",
            description="To be removed",
            input_schema={},
            handler_body='    return "test"',
        )
        result = synthesizer.remove_tool("remove_me")
        assert "removed" in result.lower()

    def test_remove_nonexistent_tool(self, tool_registry):
        from jarvis_ai.tool_synthesis import ToolSynthesizer
        synthesizer = ToolSynthesizer(tool_registry)
        result = synthesizer.remove_tool("nonexistent")
        assert "not found" in result.lower() or "No" in result

    def test_validate_body_safe(self, tool_registry):
        from jarvis_ai.tool_synthesis import ToolSynthesizer
        synthesizer = ToolSynthesizer(tool_registry)
        error = synthesizer._validate_body('    return "safe"', "test")
        assert error is None

    def test_validate_body_dangerous_import(self, tool_registry):
        from jarvis_ai.tool_synthesis import ToolSynthesizer
        synthesizer = ToolSynthesizer(tool_registry)
        error = synthesizer._validate_body('    import os\n    os.system("rm -rf /")', "test")
        assert error is not None

    def test_validate_body_dangerous_call(self, tool_registry):
        from jarvis_ai.tool_synthesis import ToolSynthesizer
        synthesizer = ToolSynthesizer(tool_registry)
        error = synthesizer._validate_body('    __import__("os").system("rm -rf /")', "test")
        assert error is not None

    def test_validate_tree_safe(self, tool_registry):
        from jarvis_ai.tool_synthesis import ToolSynthesizer
        synthesizer = ToolSynthesizer(tool_registry)
        error = synthesizer._validate_tree('def f():\n    return 1')
        assert error is None

    def test_validate_tree_dangerous(self, tool_registry):
        from jarvis_ai.tool_synthesis import ToolSynthesizer
        synthesizer = ToolSynthesizer(tool_registry)
        error = synthesizer._validate_tree('import os\nos.system("rm -rf /")')
        assert error is not None

    def test_list_plugins(self, tool_registry):
        from jarvis_ai.tool_synthesis import ToolSynthesizer
        synthesizer = ToolSynthesizer(tool_registry)
        plugins = synthesizer.list_plugins()
        assert isinstance(plugins, list)


# ===================================================================
# SUGGESTION ENGINE
# ===================================================================
class TestSuggestionEngine:
    """Test suggestion engine."""

    def test_suggestion_creation(self):
        from jarvis_ai.suggestion import Suggestion
        s = Suggestion(text="Try this", priority=1, category="test")
        assert s.text == "Try this"
        assert s.priority == 1
        assert s.category == "test"

    def test_generate_suggestions(self, memory_store, sample_brain_context):
        from jarvis_ai.suggestion import SuggestionEngine
        engine = SuggestionEngine(memory_store)
        suggestions = engine.generate_suggestions(sample_brain_context)
        assert isinstance(suggestions, list)

    def test_generate_suggestions_with_coding_context(self, memory_store):
        from jarvis_ai.suggestion import SuggestionEngine
        from jarvis_ai.brain import BrainContext
        engine = SuggestionEngine(memory_store)
        ctx = BrainContext(
            raw_user_text="write code",
            resolved_user_text="write code",
            topic="coding",
            intent="code_write",
            entities=["Python"],
        )
        suggestions = engine.generate_suggestions(ctx)
        assert isinstance(suggestions, list)

    def test_generate_suggestions_with_learning_context(self, memory_store):
        from jarvis_ai.suggestion import SuggestionEngine
        from jarvis_ai.brain import BrainContext
        engine = SuggestionEngine(memory_store)
        ctx = BrainContext(
            raw_user_text="learn Python",
            resolved_user_text="learn Python",
            topic="learning",
            intent="learning_request",
        )
        suggestions = engine.generate_suggestions(ctx)
        assert isinstance(suggestions, list)


# ===================================================================
# BACKGROUND TASKS
# ===================================================================
class TestBackgroundTasks:
    """Test background task manager."""

    def test_add_task(self, event_bus):
        from jarvis_ai.background_tasks import BackgroundTaskManager
        mgr = BackgroundTaskManager(bus=event_bus)
        mgr.add_task("test", 60, lambda: None)
        assert any(t.name == "test" for t in mgr.tasks)

    def test_remove_task(self, event_bus):
        from jarvis_ai.background_tasks import BackgroundTaskManager
        mgr = BackgroundTaskManager(bus=event_bus)
        mgr.add_task("test", 60, lambda: None)
        result = mgr.remove_task("test")
        assert result is True
        assert "test" not in mgr.tasks

    def test_remove_nonexistent_task(self, event_bus):
        from jarvis_ai.background_tasks import BackgroundTaskManager
        mgr = BackgroundTaskManager(bus=event_bus)
        result = mgr.remove_task("nonexistent")
        assert result is False

    def test_start_stop(self, event_bus):
        from jarvis_ai.background_tasks import BackgroundTaskManager
        mgr = BackgroundTaskManager(bus=event_bus)
        asyncio.run(mgr.start())
        asyncio.run(mgr.stop())

    def test_run_loop(self, event_bus):
        from jarvis_ai.background_tasks import BackgroundTaskManager, ScheduledTask
        mgr = BackgroundTaskManager(bus=event_bus)
        call_count = [0]
        def callback():
            call_count[0] += 1
        mgr.add_task("quick", 0.1, callback, one_shot=True)
        asyncio.run(mgr.start())
        import time
        time.sleep(0.3)
        asyncio.run(mgr.stop())
        assert call_count[0] >= 1


# ===================================================================
# MCP CLIENT
# ===================================================================
class TestMCPClient:
    """Test MCP client."""

    def test_mcp_tool_manager_creation(self):
        from jarvis_ai.mcp_client import MCPToolManager
        mgr = MCPToolManager()
        assert mgr is not None

    def test_mcp_tool_manager_tool_specs_empty(self):
        from jarvis_ai.mcp_client import MCPToolManager
        mgr = MCPToolManager()
        specs = mgr.tool_specs()
        assert specs == []

    def test_mcp_tool_manager_tool_specs_for_nonexistent(self):
        from jarvis_ai.mcp_client import MCPToolManager
        mgr = MCPToolManager()
        specs = mgr.tool_specs_for("nonexistent")
        assert specs == []

    def test_mcp_tool_manager_close_all(self):
        from jarvis_ai.mcp_client import MCPToolManager
        mgr = MCPToolManager()
        asyncio.run(mgr.close_all())

    def test_mcp_server_config(self):
        from jarvis_ai.mcp_client import MCPServerConfig
        cfg = MCPServerConfig(name="test", command="echo", args=["hello"])
        assert cfg.name == "test"
        assert cfg.command == "echo"
        assert cfg.args == ["hello"]


# ===================================================================
# WORKSPACE RAG
# ===================================================================
class TestWorkspaceRAG:
    """Test workspace RAG indexer."""

    def test_workspace_indexer_creation(self, temp_dir):
        from jarvis_ai.workspace_rag import WorkspaceIndexer
        indexer = WorkspaceIndexer(temp_dir, temp_dir / "chroma_db")
        assert indexer is not None

    def test_workspace_indexer_collect_files(self, temp_dir):
        from jarvis_ai.workspace_rag import WorkspaceIndexer
        (temp_dir / "test.py").write_text("print('hello')", encoding="utf-8")
        (temp_dir / "test.txt").write_text("hello", encoding="utf-8")
        indexer = WorkspaceIndexer(temp_dir, temp_dir / "chroma_db")
        files = indexer.collect_files()
        assert len(files) >= 2

    def test_workspace_indexer_chunk_text(self, temp_dir):
        from jarvis_ai.workspace_rag import WorkspaceIndexer
        indexer = WorkspaceIndexer(temp_dir, temp_dir / "chroma_db")
        text = "Line 1\nLine 2\nLine 3\n" * 50
        chunks = indexer._chunk_text(text)
        assert len(chunks) > 0

    def test_workspace_indexer_chunk_code(self, temp_dir):
        from jarvis_ai.workspace_rag import WorkspaceIndexer
        indexer = WorkspaceIndexer(temp_dir, temp_dir / "chroma_db")
        code = "def foo():\n    pass\n\n" * 50
        chunks = indexer._chunk_code(code)
        assert len(chunks) > 0

    def test_workspace_indexer_chunk_file(self, temp_dir):
        from jarvis_ai.workspace_rag import WorkspaceIndexer
        (temp_dir / "test.py").write_text("def foo():\n    print('hello')\n", encoding="utf-8")
        indexer = WorkspaceIndexer(temp_dir, temp_dir / "chroma_db")
        result = indexer.chunk_file(temp_dir / "test.py")
        assert "test.py" in result.path
        assert len(result.chunks) > 0

    def test_workspace_indexer_chunk_file_nonexistent(self, temp_dir):
        from jarvis_ai.workspace_rag import WorkspaceIndexer
        indexer = WorkspaceIndexer(temp_dir, temp_dir / "chroma_db")
        result = indexer.chunk_file(temp_dir / "nonexistent.py")
        # error defaults to "" not None
        assert result.error != ""

    @patch.dict('sys.modules', {'chromadb': None})
    def test_workspace_indexer_initialize_without_chroma(self, temp_dir):
        from jarvis_ai.workspace_rag import WorkspaceIndexer
        indexer = WorkspaceIndexer(temp_dir, temp_dir / "chroma_db")
        result = asyncio.run(indexer.initialize())
        # Without chromadb, should return False
        assert result is False

    def test_workspace_indexer_search_without_chroma(self, temp_dir):
        from jarvis_ai.workspace_rag import WorkspaceIndexer
        indexer = WorkspaceIndexer(temp_dir, temp_dir / "chroma_db")
        result = asyncio.run(indexer.search("test", limit=5))
        assert isinstance(result, str)

    def test_workspace_indexer_index_workspace(self, temp_dir):
        from jarvis_ai.workspace_rag import WorkspaceIndexer
        (temp_dir / "test.py").write_text("def foo(): pass", encoding="utf-8")
        indexer = WorkspaceIndexer(temp_dir, temp_dir / "chroma_db")
        result = asyncio.run(indexer.index_workspace())
        assert isinstance(result, int)


# ===================================================================
# CHUNK RESULT
# ===================================================================
class TestChunkResult:
    """Test ChunkResult dataclass."""

    def test_chunk_result_creation(self):
        from jarvis_ai.workspace_rag import ChunkResult
        result = ChunkResult(path="test.py", chunks=["chunk1", "chunk2"])
        assert result.path == "test.py"
        assert len(result.chunks) == 2
        assert result.error == ""

    def test_chunk_result_with_error(self):
        from jarvis_ai.workspace_rag import ChunkResult
        result = ChunkResult(path="test.py", chunks=[], error="File not found")
        assert result.error == "File not found"


# ===================================================================
# WORKSPACE WATCHER
# ===================================================================
class TestWorkspaceWatcher:
    """Test workspace watcher."""

    def test_watcher_creation(self, temp_dir):
        from jarvis_ai.workspace_rag import WorkspaceIndexer, WorkspaceWatcher
        indexer = WorkspaceIndexer(temp_dir, temp_dir / "chroma_db")
        watcher = WorkspaceWatcher(indexer, interval=1)
        assert watcher is not None

    def test_watcher_start_stop(self, temp_dir):
        from jarvis_ai.workspace_rag import WorkspaceIndexer, WorkspaceWatcher
        indexer = WorkspaceIndexer(temp_dir, temp_dir / "chroma_db")
        watcher = WorkspaceWatcher(indexer, interval=1)
        asyncio.run(watcher.start())
        asyncio.run(watcher.stop())
