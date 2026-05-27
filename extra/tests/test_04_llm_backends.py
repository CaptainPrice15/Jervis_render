"""
====================================================================
TEST SUITE 4: LLM Backends
====================================================================
Covers: llm.py, LocalBackend, OpenAIBackend, OllamaBackend
Tests: all pattern matching, response generation, intent routing,
       follow-up handling, capability questions, weather extraction,
       YouTube/music queries, email composition, code generation,
       memory queries, learned skills, research, workspace inspection,
       system status, self-learning, search queries
====================================================================
"""
import asyncio
import json
import pytest


# ===================================================================
# LOCAL BACKEND - GREETINGS & BASIC
# ===================================================================
class TestLocalBackendGreetings:
    """Test greeting and basic response handling."""

    def _run_async(self, coro):
        """Run an async coroutine, handling Python 3.14+ event loop requirements."""
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as pool:
                    future = pool.submit(asyncio.run, coro)
                    return future.result(timeout=10)
            return loop.run_until_complete(coro)
        except RuntimeError:
            return asyncio.run(coro)

    def _respond(self, text, backend=None, memory=None, brain_ctx=None):
        from jarvis_ai.llm import LocalBackend
        if backend is None:
            backend = LocalBackend("Jervis", "Boss", False, "test")
        messages = [{"role": "user", "content": text}]
        async def tool_exec(name, args):
            return f"Tool {name} result"
        async def run():
            resp = await backend.respond_full(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=tool_exec,
                memory=memory,
                brain_context=brain_ctx,
            )
            return resp.text
        return self._run_async(run())

    def test_hello_response(self):
        result = self._respond("hi")
        assert "Hello" in result or "Boss" in result

    def test_hello_response_lowercase(self):
        result = self._respond("hello")
        assert "Hello" in result or "Boss" in result

    def test_hey_response(self):
        result = self._respond("hey")
        assert "Hello" in result or "Boss" in result

    def test_who_are_you(self):
        result = self._respond("who are you")
        assert "Jervis" in result

    def test_online_ready(self):
        result = self._respond("hi")
        assert "ready" in result.lower() or "online" in result.lower()


# ===================================================================
# LOCAL BACKEND - CAPABILITY QUESTIONS
# ===================================================================
class TestLocalBackendCapabilities:
    """Test capability question responses."""

    def _respond(self, text):
        from jarvis_ai.llm import LocalBackend
        backend = LocalBackend("Jervis", "Boss", True, "power")
        messages = [{"role": "user", "content": text}]
        import asyncio
        async def tool_exec(name, args):
            return f"Tool {name} result"
        async def run():
            resp = await backend.respond_full(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=tool_exec,
            )
            return resp.text
        return asyncio.run(run())

    def test_what_can_you_do(self):
        result = self._respond("what can you do")
        assert "power" in result.lower() or "mode" in result.lower()

    def test_capabilities_question(self):
        result = self._respond("what are your capabilities")
        assert len(result) > 0

    def test_your_abilities(self):
        result = self._respond("tell me about your abilities")
        assert len(result) > 0


# ===================================================================
# LOCAL BACKEND - ASSISTANT ACTIVITY
# ===================================================================
class TestLocalBackendActivity:
    """Test assistant activity queries."""

    def _respond(self, text):
        from jarvis_ai.llm import LocalBackend
        backend = LocalBackend("Jervis", "Boss", False, "test")
        messages = [{"role": "user", "content": text}]
        import asyncio
        async def tool_exec(name, args):
            return f"Tool {name} result"
        async def run():
            resp = await backend.respond_full(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=tool_exec,
            )
            return resp.text
        return asyncio.run(run())

    def test_what_are_you_doing(self):
        result = self._respond("what are you doing")
        assert "standing by" in result.lower() or "here" in result.lower()

    def test_wyd(self):
        result = self._respond("wyd")
        assert "standing by" in result.lower() or "here" in result.lower()

    def test_whats_up(self):
        result = self._respond("whats up")
        assert "standing by" in result.lower() or "here" in result.lower()


# ===================================================================
# LOCAL BACKEND - WEATHER
# ===================================================================
class TestLocalBackendWeather:
    """Test weather query handling."""

    def _respond(self, text):
        from jarvis_ai.llm import LocalBackend
        backend = LocalBackend("Jervis", "Boss", False, "test")
        messages = [{"role": "user", "content": text}]
        import asyncio
        async def tool_exec(name, args):
            if name == "get_weather":
                return "Weather: Sunny, 25C"
            return f"Tool {name} result"
        async def run():
            resp = await backend.respond_full(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=tool_exec,
            )
            return resp.text
        return asyncio.run(run())

    def test_weather_query(self):
        result = self._respond("what is the weather in London")
        assert "Sunny" in result or "Weather" in result or "25" in result

    def test_temperature_query(self):
        result = self._respond("what is the temperature in Paris")
        assert "Sunny" in result or "Weather" in result or "25" in result

    def test_forecast_query(self):
        result = self._respond("forecast for New York")
        assert "Sunny" in result or "Weather" in result or "25" in result


# ===================================================================
# LOCAL BACKEND - TIME
# ===================================================================
class TestLocalBackendTime:
    """Test time query handling."""

    def _respond(self, text):
        from jarvis_ai.llm import LocalBackend
        backend = LocalBackend("Jervis", "Boss", False, "test")
        messages = [{"role": "user", "content": text}]
        import asyncio
        async def tool_exec(name, args):
            if name == "current_time":
                return "The current time is 3:00 PM on Monday."
            return f"Tool {name} result"
        async def run():
            resp = await backend.respond_full(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=tool_exec,
            )
            return resp.text
        return asyncio.run(run())

    def test_time_query(self):
        result = self._respond("what time is it")
        assert "3:00" in result or "PM" in result

    def test_date_query(self):
        result = self._respond("what is the date")
        assert "Monday" in result or "time" in result.lower()


# ===================================================================
# LOCAL BACKEND - YOUTUBE / MUSIC
# ===================================================================
class TestLocalBackendMedia:
    """Test YouTube and music query handling."""

    def _respond(self, text):
        from jarvis_ai.llm import LocalBackend
        backend = LocalBackend("Jervis", "Boss", False, "test")
        messages = [{"role": "user", "content": text}]
        import asyncio
        async def tool_exec(name, args):
            return f"Browser action: {args}"
        async def run():
            resp = await backend.respond_full(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=tool_exec,
            )
            return resp.text
        return asyncio.run(run())

    def test_play_youtube(self):
        result = self._respond("play Bohemian Rhapsody on youtube")
        assert "Browser" in result or "youtube" in result.lower()

    def test_play_music(self):
        result = self._respond("play music")
        assert "Browser" in result or "music" in result.lower()

    def test_play_song(self):
        result = self._respond("play song Yesterday")
        assert "Browser" in result or "music" in result.lower()

    def test_open_youtube(self):
        result = self._respond("open youtube")
        assert "Browser" in result or "youtube" in result.lower()

    def test_play_music_genre(self):
        result = self._respond("play music jazz")
        assert "Browser" in result or "music" in result.lower()


# ===================================================================
# LOCAL BACKEND - EMAIL COMPOSITION
# ===================================================================
class TestLocalBackendEmail:
    """Test email composition query handling."""

    def _respond(self, text):
        from jarvis_ai.llm import LocalBackend
        backend = LocalBackend("Jervis", "Boss", False, "test")
        messages = [{"role": "user", "content": text}]
        import asyncio
        async def tool_exec(name, args):
            return f"Email action: {args}"
        async def run():
            resp = await backend.respond_full(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=tool_exec,
            )
            return resp.text
        return asyncio.run(run())

    def test_write_email(self):
        result = self._respond("write email to boss about meeting")
        assert "Email" in result or "compose" in result.lower()

    def test_compose_email(self):
        result = self._respond("compose email to alice")
        assert "Email" in result or "compose" in result.lower()

    def test_send_email(self):
        result = self._respond("send email to team")
        assert "Email" in result or "compose" in result.lower()


# ===================================================================
# LOCAL BACKEND - SEARCH
# ===================================================================
class TestLocalBackendSearch:
    """Test search query handling."""

    def _respond(self, text):
        from jarvis_ai.llm import LocalBackend
        backend = LocalBackend("Jervis", "Boss", False, "test")
        messages = [{"role": "user", "content": text}]
        import asyncio
        async def tool_exec(name, args):
            return f"Search result for {args}"
        async def run():
            resp = await backend.respond_full(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=tool_exec,
            )
            return resp.text
        return asyncio.run(run())

    def test_search_web(self):
        result = self._respond("search web for Python tutorials")
        # Local backend calls tool_executor for browser_action
        assert isinstance(result, str)
        assert len(result) > 0

    def test_search_google(self):
        result = self._respond("search google for AI news")
        assert isinstance(result, str)
        assert len(result) > 0

    def test_search_for(self):
        result = self._respond("search for machine learning")
        assert isinstance(result, str)
        assert len(result) > 0

    def test_search_chrome(self):
        result = self._respond("search for news in chrome")
        assert isinstance(result, str)
        assert len(result) > 0

    def test_search_incognito(self):
        result = self._respond("search for news in incognito")
        assert isinstance(result, str)
        assert len(result) > 0


# ===================================================================
# LOCAL BACKEND - CODE GENERATION
# ===================================================================
class TestLocalBackendCode:
    """Test code generation responses."""

    def _respond(self, text):
        from jarvis_ai.llm import LocalBackend
        backend = LocalBackend("Jervis", "Boss", False, "test")
        messages = [{"role": "user", "content": text}]
        import asyncio
        async def tool_exec(name, args):
            if name == "delegate_to_agent":
                import json
                try:
                    parsed = json.loads(args)
                    if parsed.get("agent_name") == "coding_agent":
                        resp = await backend.respond_full(
                            system_prompt="You are CODING AGENT.",
                            messages=[{"role": "user", "content": parsed.get("task")}],
                            tools=[],
                            tool_executor=tool_exec,
                        )
                        return resp.text
                except Exception:
                    pass
            return f"Tool {name} result"
        async def run():
            resp = await backend.respond_full(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=tool_exec,
            )
            return resp.text
        return asyncio.run(run())

    def test_hello_world_code(self):
        result = self._respond("write python code to print hello world")
        assert "python" in result.lower() or "print" in result.lower() or "hello" in result.lower()

    def test_fibonacci_code(self):
        result = self._respond("write python code for fibonacci")
        assert "fibonacci" in result.lower() or "python" in result.lower()

    def test_calculator_code(self):
        result = self._respond("write python code to add numbers")
        assert "add" in result.lower() or "python" in result.lower()

    def test_csharp_code(self):
        result = self._respond("write C# code for sorting")
        assert "csharp" in result.lower() or "c#" in result.lower() or "code" in result.lower()

    def test_refactor_prompt(self):
        result = self._respond("refactor the code")
        assert len(result) > 0

    def test_run_code_prompt(self):
        result = self._respond("run the code")
        assert len(result) > 0


# ===================================================================
# LOCAL BACKEND - MEMORY QUERIES
# ===================================================================
class TestLocalBackendMemory:
    """Test memory-related query handling."""

    def _respond(self, text, memory_store=None):
        from jarvis_ai.llm import LocalBackend
        backend = LocalBackend("Jervis", "Boss", False, "test")
        messages = [{"role": "user", "content": text}]
        import asyncio
        async def tool_exec(name, args):
            return f"Tool {name} result"
        async def run():
            resp = await backend.respond_full(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=tool_exec,
                memory=memory_store,
            )
            return resp.text
        return asyncio.run(run())

    def test_what_do_you_know_about_me(self, memory_store):
        memory_store.set_profile_value("name", "Alice")
        memory_store.add_fact("Alice likes Python", source="test")
        result = self._respond("what do you know about me", memory_store)
        assert "Alice" in result or "remember" in result.lower()

    def test_who_am_i(self, memory_store):
        memory_store.set_profile_value("name", "Bob")
        result = self._respond("who am i", memory_store)
        assert "Bob" in result or "remember" in result.lower()

    def test_what_is_my_name(self, memory_store):
        memory_store.set_profile_value("name", "Charlie")
        result = self._respond("what is my name", memory_store)
        assert "Charlie" in result

    def test_what_am_i_working_on(self, memory_store):
        memory_store.set_context_value("current_focus", "Building API")
        result = self._respond("what am I working on", memory_store)
        assert "Building API" in result or "focus" in result.lower()

    def test_what_are_my_preferences(self, memory_store):
        memory_store.set_preference("theme", "dark")
        result = self._respond("what are my preferences", memory_store)
        assert "dark" in result or "preference" in result.lower()

    def test_what_is_my_current_task(self, memory_store):
        memory_store.set_context_value("active_task", "Fixing bugs")
        result = self._respond("what is my current task", memory_store)
        assert "Fixing bugs" in result or "task" in result.lower()

    def test_do_you_know_my_name(self, memory_store):
        memory_store.set_profile_value("name", "Dave")
        result = self._respond("do you know my name", memory_store)
        assert "Dave" in result

    def test_no_name_yet(self, memory_store):
        result = self._respond("what is my name", memory_store)
        assert "don't know" in result.lower() or "name" in result.lower()


# ===================================================================
# LOCAL BACKEND - FOLLOW-UP
# ===================================================================
class TestLocalBackendFollowUp:
    """Test follow-up handling."""

    def _respond(self, text, memory_store=None):
        from jarvis_ai.llm import LocalBackend
        backend = LocalBackend("Jervis", "Boss", False, "test")
        messages = [{"role": "user", "content": text}]
        import asyncio
        async def tool_exec(name, args):
            return f"Tool {name} result"
        async def run():
            resp = await backend.respond_full(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=tool_exec,
                memory=memory_store,
            )
            return resp.text
        return asyncio.run(run())

    def test_do_it(self, memory_store):
        memory_store.set_context_value("current_focus", "Python project")
        result = self._respond("do it", memory_store)
        assert len(result) > 0

    def test_do_that(self, memory_store):
        memory_store.set_context_value("current_focus", "Build API")
        result = self._respond("do that", memory_store)
        assert len(result) > 0

    def test_continue(self, memory_store):
        memory_store.set_context_value("current_focus", "Writing code")
        result = self._respond("continue", memory_store)
        assert len(result) > 0

    def test_go_ahead(self, memory_store):
        memory_store.set_context_value("current_focus", "Testing")
        result = self._respond("go ahead", memory_store)
        assert len(result) > 0


# ===================================================================
# LOCAL BACKEND - NOTES
# ===================================================================
class TestLocalBackendNotes:
    """Test note handling."""

    def _respond(self, text):
        from jarvis_ai.llm import LocalBackend
        backend = LocalBackend("Jervis", "Boss", False, "test")
        messages = [{"role": "user", "content": text}]
        import asyncio
        async def tool_exec(name, args):
            return f"Note action: {args}"
        async def run():
            resp = await backend.respond_full(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=tool_exec,
            )
            return resp.text
        return asyncio.run(run())

    def test_read_notes(self):
        result = self._respond("read notes")
        assert "Note" in result or "note" in result.lower()

    def test_save_note(self):
        result = self._respond("save note: Meeting at 3pm")
        assert "Note" in result or "note" in result.lower()


# ===================================================================
# LOCAL BACKEND - FILE OPERATIONS
# ===================================================================
class TestLocalBackendFiles:
    """Test file operation handling."""

    def _respond(self, text):
        from jarvis_ai.llm import LocalBackend
        backend = LocalBackend("Jervis", "Boss", False, "test")
        messages = [{"role": "user", "content": text}]
        import asyncio
        async def tool_exec(name, args):
            return f"File action: {args}"
        async def run():
            resp = await backend.respond_full(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=tool_exec,
            )
            return resp.text
        return asyncio.run(run())

    def test_list_files(self):
        result = self._respond("list files in .")
        assert "File" in result or "file" in result.lower()

    def test_show_files(self):
        result = self._respond("show files in src")
        assert "File" in result or "src" in result.lower()

    def test_read_file(self):
        result = self._respond("read file test.txt")
        assert "File" in result or "test.txt" in result

    def test_write_file(self):
        result = self._respond('write file test.txt: Hello World')
        assert "File" in result or "test.txt" in result

    def test_run_file(self):
        result = self._respond("run file script.py")
        assert "script.py" in result or "python" in result.lower()


# ===================================================================
# LOCAL BACKEND - OPEN/LAUNCH
# ===================================================================
class TestLocalBackendOpen:
    """Test open/launch handling."""

    def _respond(self, text):
        from jarvis_ai.llm import LocalBackend
        backend = LocalBackend("Jervis", "Boss", False, "test")
        messages = [{"role": "user", "content": text}]
        import asyncio
        async def tool_exec(name, args):
            return f"Open action: {args}"
        async def run():
            resp = await backend.respond_full(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=tool_exec,
            )
            return resp.text
        return asyncio.run(run())

    def test_open_target(self):
        result = self._respond("open Chrome")
        assert "Open" in result or "Chrome" in result

    def test_launch_target(self):
        result = self._respond("launch VSCode")
        assert "Open" in result or "VSCode" in result

    def test_open_in_incognito(self):
        result = self._respond("open in incognito github.com")
        assert "Open" in result or "incognito" in result.lower()

    def test_open_in_app_mode(self):
        result = self._respond("open in app mode google.com")
        assert "Open" in result or "app" in result.lower()


# ===================================================================
# LOCAL BACKEND - VOLUME
# ===================================================================
class TestLocalBackendVolume:
    """Test volume control handling."""

    def _respond(self, text):
        from jarvis_ai.llm import LocalBackend
        backend = LocalBackend("Jervis", "Boss", False, "test")
        messages = [{"role": "user", "content": text}]
        import asyncio
        async def tool_exec(name, args):
            return f"Volume action: {args}"
        async def run():
            resp = await backend.respond_full(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=tool_exec,
            )
            return resp.text
        return asyncio.run(run())

    def test_mute(self):
        result = self._respond("mute audio")
        assert "Volume" in result or "mute" in result.lower()

    def test_unmute(self):
        result = self._respond("unmute audio")
        assert "Volume" in result or "unmute" in result.lower()

    def test_volume_up(self):
        result = self._respond("volume up")
        assert "Volume" in result or "up" in result.lower()

    def test_volume_down(self):
        result = self._respond("volume down")
        assert "Volume" in result or "down" in result.lower()

    def test_increase_volume(self):
        result = self._respond("increase volume")
        assert "Volume" in result or "up" in result.lower()

    def test_decrease_volume(self):
        result = self._respond("decrease volume")
        assert "Volume" in result or "down" in result.lower()


# ===================================================================
# LOCAL BACKEND - SHELL
# ===================================================================
class TestLocalBackendShell:
    """Test shell command handling."""

    def _respond(self, text):
        from jarvis_ai.llm import LocalBackend
        backend = LocalBackend("Jervis", "Boss", False, "test")
        messages = [{"role": "user", "content": text}]
        import asyncio
        async def tool_exec(name, args):
            return f"Shell: {args}"
        async def run():
            resp = await backend.respond_full(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=tool_exec,
            )
            return resp.text
        return asyncio.run(run())

    def test_run_command(self):
        result = self._respond("run command dir")
        assert "Shell" in result or "dir" in result

    def test_shell_command(self):
        result = self._respond("shell ls -la")
        assert "Shell" in result or "ls" in result

    def test_run_shell_like(self):
        result = self._respond("run dir /w")
        assert "Shell" in result or "dir" in result


# ===================================================================
# LOCAL BACKEND - SYSTEM STATUS
# ===================================================================
class TestLocalBackendSystemStatus:
    """Test system status queries."""

    def _respond(self, text):
        from jarvis_ai.llm import LocalBackend
        backend = LocalBackend("Jervis", "Boss", False, "test")
        messages = [{"role": "user", "content": text}]
        import asyncio
        async def tool_exec(name, args):
            if "guardian" in name.lower() or "threat" in name.lower():
                return f"Status: {name} OK"
            return f"Tool {name} result"
        async def run():
            resp = await backend.respond_full(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=tool_exec,
            )
            return resp.text
        return asyncio.run(run())

    def test_system_status(self):
        result = self._respond("system status")
        assert "Status" in result or "Briefing" in result

    def test_guardian_status(self):
        result = self._respond("guardian status")
        assert "Status" in result or "Briefing" in result

    def test_threat_status(self):
        result = self._respond("threat status")
        assert "Status" in result or "Briefing" in result

    def test_threats(self):
        result = self._respond("threats")
        assert "Status" in result or "Briefing" in result


# ===================================================================
# LOCAL BACKEND - LEARNED SKILLS
# ===================================================================
class TestLocalBackendLearnedSkills:
    """Test learned skill queries."""

    def _respond(self, text, memory_store=None):
        from jarvis_ai.llm import LocalBackend
        backend = LocalBackend("Jervis", "Boss", True, "test")
        messages = [{"role": "user", "content": text}]
        import asyncio
        async def tool_exec(name, args):
            return f"Tool {name} result"
        async def run():
            resp = await backend.respond_full(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=tool_exec,
                memory=memory_store,
            )
            return resp.text
        return asyncio.run(run())

    def test_list_learned_skills(self, memory_store):
        memory_store.add_learned_ability("Python decorators", topic="decorators")
        result = self._respond("list learned skills", memory_store)
        assert "decorators" in result.lower() or "skill" in result.lower()

    def test_test_learned_skill(self, memory_store):
        memory_store.add_learned_ability("Async programming", topic="asyncio")
        result = self._respond("test it", memory_store)
        assert "asyncio" in result.lower() or "skill" in result.lower() or "testing" in result.lower()


# ===================================================================
# LOCAL BACKEND - LEARNING
# ===================================================================
class TestLocalBackendLearning:
    """Test learning request handling."""

    def _respond(self, text, memory_store=None):
        from jarvis_ai.llm import LocalBackend
        backend = LocalBackend("Jervis", "Boss", True, "test")
        messages = [{"role": "user", "content": text}]
        import asyncio
        async def tool_exec(name, args):
            return f"Tool {name} result"
        async def run():
            resp = await backend.respond_full(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=tool_exec,
                memory=memory_store,
            )
            return resp.text
        return asyncio.run(run())

    def test_learn_request(self, memory_store):
        result = self._respond("learn Python decorators", memory_store)
        assert len(result) > 0

    def test_learn_with_topic(self, memory_store):
        result = self._respond("learn about asyncio", memory_store)
        assert len(result) > 0


# ===================================================================
# LOCAL BACKEND - WORKSPACE
# ===================================================================
class TestLocalBackendWorkspace:
    """Test workspace inspection."""

    def _respond(self, text):
        from jarvis_ai.llm import LocalBackend
        backend = LocalBackend("Jervis", "Boss", False, "test")
        messages = [{"role": "user", "content": text}]
        import asyncio
        async def tool_exec(name, args):
            return f"Workspace: {args}"
        async def run():
            resp = await backend.respond_full(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=tool_exec,
            )
            return resp.text
        return asyncio.run(run())

    def test_inspect_workspace(self):
        result = self._respond("inspect workspace")
        assert "Workspace" in result


# ===================================================================
# LOCAL BACKEND - RESEARCH
# ===================================================================
class TestLocalBackendResearch:
    """Test research request handling."""

    def _respond(self, text):
        from jarvis_ai.llm import LocalBackend
        backend = LocalBackend("Jervis", "Boss", False, "test")
        messages = [{"role": "user", "content": text}]
        import asyncio
        async def tool_exec(name, args):
            return f"Research: {args}"
        async def run():
            resp = await backend.respond_full(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=tool_exec,
            )
            return resp.text
        return asyncio.run(run())

    def test_research_request(self):
        result = self._respond("research AI trends")
        assert "Research" in result or "AI" in result


# ===================================================================
# LOCAL BACKEND - GENERAL CONTEXT
# ===================================================================
class TestLocalBackendGeneral:
    """Test general context replies."""

    def _respond(self, text):
        from jarvis_ai.llm import LocalBackend
        backend = LocalBackend("Jervis", "Boss", False, "test")
        messages = [{"role": "user", "content": text}]
        import asyncio
        async def tool_exec(name, args):
            return f"Tool {name} result"
        async def run():
            resp = await backend.respond_full(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=tool_exec,
            )
            return resp.text
        return asyncio.run(run())

    def test_unknown_query(self):
        result = self._respond("tell me something random")
        # Should return a general context reply, not crash
        assert isinstance(result, str)

    def test_empty_query(self):
        result = self._respond("")
        assert isinstance(result, str)


# ===================================================================
# LLM HELPER FUNCTIONS
# ===================================================================
class TestLLMHelpers:
    """Test standalone LLM helper functions."""

    def test_extract_chrome_url(self):
        from jarvis_ai.llm import _extract_chrome_url
        result = _extract_chrome_url("open github.com in chrome")
        assert "github.com" in result

    def test_extract_chrome_url_incognito(self):
        from jarvis_ai.llm import _extract_chrome_url
        result = _extract_chrome_url("open google in incognito")
        assert "google" in result or "google.com" in result

    def test_extract_chrome_url_none(self):
        from jarvis_ai.llm import _extract_chrome_url
        result = _extract_chrome_url("hello world")
        assert result == ""

    def test_extract_weather_location(self):
        from jarvis_ai.llm import _extract_weather_location
        result = _extract_weather_location("what is the weather in London")
        assert "London" in result

    def test_extract_weather_location_forecast(self):
        from jarvis_ai.llm import _extract_weather_location
        result = _extract_weather_location("forecast for Paris")
        assert "Paris" in result

    def test_extract_weather_none(self):
        from jarvis_ai.llm import _extract_weather_location
        result = _extract_weather_location("hello")
        assert result == ""

    def test_is_capability_question(self):
        from jarvis_ai.llm import _is_capability_question
        assert _is_capability_question("what can you do") is True
        assert _is_capability_question("what are your capabilities") is True
        assert _is_capability_question("hello") is False

    def test_extract_self_learning_topic(self):
        from jarvis_ai.llm import _extract_self_learning_topic
        result = _extract_self_learning_topic("learn Python")
        assert "Python" in result

    def test_extract_self_learning_none(self):
        from jarvis_ai.llm import _extract_self_learning_topic
        result = _extract_self_learning_topic("hello")
        assert result == ""

    def test_extract_research_topic(self):
        from jarvis_ai.llm import _extract_research_topic
        result = _extract_research_topic("research AI")
        assert "AI" in result

    def test_extract_research_none(self):
        from jarvis_ai.llm import _extract_research_topic
        result = _extract_research_topic("hello")
        assert result == ""

    def test_is_workspace_inspection(self):
        from jarvis_ai.llm import _is_workspace_inspection_request
        assert _is_workspace_inspection_request("inspect workspace") is True
        assert _is_workspace_inspection_request("hello") is False

    def test_is_test_learned_skill(self):
        from jarvis_ai.llm import _is_test_learned_skill_request
        assert _is_test_learned_skill_request("test it") is True
        assert _is_test_learned_skill_request("try that") is True
        assert _is_test_learned_skill_request("hello") is False

    def test_is_list_learned_skills(self):
        from jarvis_ai.llm import _is_list_learned_skills_request
        assert _is_list_learned_skills_request("list learned skills") is True
        assert _is_list_learned_skills_request("hello") is False

    def test_extract_youtube_play_query(self):
        from jarvis_ai.llm import _extract_youtube_play_query
        result = _extract_youtube_play_query("play Bohemian Rhapsody on youtube")
        assert "Bohemian Rhapsody" in result

    def test_is_youtube_play_request(self):
        from jarvis_ai.llm import _is_youtube_play_request
        assert _is_youtube_play_request("play video on youtube") is True
        assert _is_youtube_play_request("hello") is False

    def test_extract_song_query(self):
        from jarvis_ai.llm import _extract_song_query
        result = _extract_song_query("play song Yesterday")
        assert "Yesterday" in result

    def test_extract_music_query(self):
        from jarvis_ai.llm import _extract_music_query
        result = _extract_music_query("play music jazz")
        assert "jazz" in result

    def test_extract_search_query(self):
        from jarvis_ai.llm import _extract_search_query
        result = _extract_search_query("search for Python tutorials")
        assert "Python tutorials" in result

    def test_extract_search_none(self):
        from jarvis_ai.llm import _extract_search_query
        result = _extract_search_query("hello")
        assert result == ""

    def test_build_memory_summary(self, memory_store):
        from jarvis_ai.llm import _build_memory_summary
        memory_store.set_profile_value("name", "Alice")
        memory_store.add_fact("Alice likes Python", source="test")
        result = _build_memory_summary(memory_store)
        assert "Alice" in result or "Python" in result or "remember" in result.lower()

    def test_build_memory_summary_empty(self, memory_store):
        from jarvis_ai.llm import _build_memory_summary
        result = _build_memory_summary(memory_store)
        assert "don't have" in result.lower() or "information" in result.lower() or "much" in result.lower()

    def test_follow_up_reply(self, memory_store):
        from jarvis_ai.llm import _follow_up_reply
        result = _follow_up_reply(memory_store)
        assert isinstance(result, str)

    def test_generate_python_snippet(self):
        from jarvis_ai.llm import _generate_python_snippet
        result = _generate_python_snippet("hello world")
        assert "print" in result.lower() or "hello" in result.lower()

    def test_generate_csharp_snippet(self):
        from jarvis_ai.llm import _generate_csharp_snippet
        result = _generate_csharp_snippet("sorting")
        assert "csharp" in result.lower() or "c#" in result.lower()

    def test_recent_user_context(self):
        from jarvis_ai.llm import _recent_user_context
        result = _recent_user_context([])
        assert isinstance(result, dict)

    def test_refactor_prompt(self):
        from jarvis_ai.llm import _refactor_prompt
        result = _refactor_prompt({}, None)
        assert isinstance(result, str)

    def test_run_code_prompt(self):
        from jarvis_ai.llm import _run_code_prompt
        result = _run_code_prompt({}, None)
        assert isinstance(result, str)

    def test_general_context_reply(self):
        from jarvis_ai.llm import _general_context_reply
        result = _general_context_reply(None, None)
        assert isinstance(result, str)

    def test_reply_from_matching_learned_skill_empty(self, memory_store):
        from jarvis_ai.llm import _reply_from_matching_learned_skill
        result = _reply_from_matching_learned_skill(memory_store, "hello")
        assert result == ""

    def test_extract_auto_learnable_request(self):
        from jarvis_ai.llm import _extract_auto_learnable_request
        result = _extract_auto_learnable_request("can you teach me Python")
        assert "teach me Python" in result or "Python" in result

    def test_extract_auto_learnable_request_none(self):
        from jarvis_ai.llm import _extract_auto_learnable_request
        result = _extract_auto_learnable_request("can you hear me")
        assert result == ""

    def test_is_code_requirement_follow_up(self):
        from jarvis_ai.llm import _is_code_requirement_follow_up
        result = _is_code_requirement_follow_up(None, None, "test")
        assert result is False

    def test_merge_code_focus_and_requirement(self):
        from jarvis_ai.llm import _merge_code_focus_and_requirement
        result = _merge_code_focus_and_requirement("Build API", "with authentication")
        assert "Build API" in result


# ===================================================================
# LLMResponse
# ===================================================================
class TestLLMResponse:
    """Test LLMResponse dataclass."""

    def test_llm_response_creation(self):
        from jarvis_ai.llm import LLMResponse
        resp = LLMResponse(text="Hello")
        assert resp.text == "Hello"


# ===================================================================
# LOCAL BACKEND - SYSTEM PROMPT ENHANCEMENT
# ===================================================================
class TestLocalBackendSystemPromptEnhancement:
    """Test system prompt enhancement with context."""

    def test_enhance_with_name(self, memory_store):
        from jarvis_ai.llm import LocalBackend
        from jarvis_ai.brain import BrainContext
        backend = LocalBackend("Jervis", "Boss", False, "test")
        memory_store.set_profile_value("name", "Alice")
        ctx = BrainContext(raw_user_text="hi", resolved_user_text="hi", topic="general", intent="general")
        enhanced = backend._enhance_system_prompt_with_context("System prompt", memory_store, ctx)
        assert "Alice" in enhanced

    def test_enhance_with_focus(self, memory_store):
        from jarvis_ai.llm import LocalBackend
        from jarvis_ai.brain import BrainContext
        backend = LocalBackend("Jervis", "Boss", False, "test")
        memory_store.set_context_value("current_focus", "Python project")
        ctx = BrainContext(raw_user_text="hi", resolved_user_text="hi", topic="general", intent="general", current_focus="Python project")
        enhanced = backend._enhance_system_prompt_with_context("System prompt", memory_store, ctx)
        assert "Python project" in enhanced

    def test_enhance_with_entities(self, memory_store):
        from jarvis_ai.llm import LocalBackend
        from jarvis_ai.brain import BrainContext
        backend = LocalBackend("Jervis", "Boss", False, "test")
        ctx = BrainContext(raw_user_text="hi", resolved_user_text="hi", topic="general", intent="general", entities=["Python", "AI"])
        enhanced = backend._enhance_system_prompt_with_context("System prompt", memory_store, ctx)
        assert "Python" in enhanced or "AI" in enhanced

    def test_enhance_with_memories(self, memory_store):
        from jarvis_ai.llm import LocalBackend
        from jarvis_ai.brain import BrainContext
        backend = LocalBackend("Jervis", "Boss", False, "test")
        ctx = BrainContext(raw_user_text="hi", resolved_user_text="hi", topic="general", intent="general", related_memories=["Python is great"])
        enhanced = backend._enhance_system_prompt_with_context("System prompt", memory_store, ctx)
        assert "Python is great" in enhanced

    def test_enhance_no_context(self, memory_store):
        from jarvis_ai.llm import LocalBackend
        from jarvis_ai.brain import BrainContext
        backend = LocalBackend("Jervis", "Boss", False, "test")
        ctx = BrainContext(raw_user_text="hi", resolved_user_text="hi", topic="general", intent="general")
        enhanced = backend._enhance_system_prompt_with_context("System prompt", memory_store, ctx)
        # The system prompt is enhanced with contextual information even with minimal context
        assert "System prompt" in enhanced
        assert isinstance(enhanced, str)
        assert len(enhanced) > 0

    def test_enhance_with_core_directive(self, memory_store):
        from jarvis_ai.llm import LocalBackend
        from jarvis_ai.brain import BrainContext
        backend = LocalBackend("Jervis", "Boss", False, "test")
        ctx = BrainContext(raw_user_text="hi", resolved_user_text="hi", topic="general", intent="general")
        ctx.core_directive = "CRITICAL: Always be helpful"
        enhanced = backend._enhance_system_prompt_with_context("System prompt", memory_store, ctx)
        assert "CRITICAL" in enhanced

    def test_enhance_with_learning_topic(self, memory_store):
        from jarvis_ai.llm import LocalBackend
        from jarvis_ai.brain import BrainContext
        backend = LocalBackend("Jervis", "Boss", True, "test")
        ctx = BrainContext(raw_user_text="hi", resolved_user_text="hi", topic="general", intent="general", autonomous_learning_topic="asyncio")
        enhanced = backend._enhance_system_prompt_with_context("System prompt", memory_store, ctx)
        assert "asyncio" in enhanced


# ===================================================================
# LOCAL BACKEND - RESPOND STREAMING
# ===================================================================
class TestLocalBackendStreaming:
    """Test streaming response."""

    def test_respond_stream(self):
        from jarvis_ai.llm import LocalBackend
        backend = LocalBackend("Jervis", "Boss", False, "test")
        messages = [{"role": "user", "content": "hi"}]
        import asyncio
        async def tool_exec(name, args):
            return ""
        async def run():
            chunks = []
            async for chunk in backend.respond(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=tool_exec,
            ):
                chunks.append(chunk)
            return "".join(chunks)
        result = asyncio.run(run())
        assert "Hello" in result or "Boss" in result


# ===================================================================
# LOCAL BACKEND - TOOL EXECUTOR NONE
# ===================================================================
class TestLocalBackendNoToolExecutor:
    """Test handling of None tool_executor."""

    def test_none_tool_executor(self):
        from jarvis_ai.llm import LocalBackend
        backend = LocalBackend("Jervis", "Boss", False, "test")
        messages = [{"role": "user", "content": "hello"}]
        import asyncio
        async def run():
            resp = await backend.respond_full(
                system_prompt="You are Jervis.",
                messages=messages,
                tools=[],
                tool_executor=None,
            )
            return resp.text
        result = asyncio.run(run())
        assert isinstance(result, str)
