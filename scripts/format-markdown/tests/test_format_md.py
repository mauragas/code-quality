from __future__ import annotations

import importlib.util
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parents[1] / 'format_md.py'
MODULE_SPEC = importlib.util.spec_from_file_location('format_md', SCRIPT_PATH)
assert MODULE_SPEC is not None and MODULE_SPEC.loader is not None
format_md = importlib.util.module_from_spec(MODULE_SPEC)
MODULE_SPEC.loader.exec_module(format_md)


class FormatMarkdownTests(unittest.TestCase):
    def _create_temp_repo_root(self, temp_dir: str) -> Path:
        repo_root = Path(temp_dir)
        (repo_root / '.git').mkdir()
        return repo_root

    def test_align_table_preserves_alignment_markers(self) -> None:
        lines = [
            '| Name | Value |',
            '| :--- | ---: |',
            '| Alpha | 10 |',
        ]

        aligned = format_md.align_table(lines)

        self.assertEqual(aligned[1], '| :---- | ----: |')
        self.assertTrue(aligned[2].startswith('| Alpha '))

    def test_split_table_cells_preserves_pipes_in_code_spans_escapes_and_links(self) -> None:
        self.assertEqual(
            format_md.split_markdown_table_cells('| `x|y` | c |'),
            [' `x|y` ', ' c '],
        )
        self.assertEqual(
            format_md.split_markdown_table_cells(r'| a\|b | c |'),
            [r' a\|b ', ' c '],
        )
        self.assertEqual(
            format_md.split_markdown_table_cells('| [x|y](https://example.invalid/a|b) | c |'),
            [' [x|y](https://example.invalid/a|b) ', ' c '],
        )

    def test_align_tables_skips_nested_fence_content(self) -> None:
        text = (
            '````\n'
            '```\n'
            'not a table | code\n'
            '````\n'
            '\n'
            '| a | b |\n'
            '|---|---|\n'
            '| `x|y` | c |'
        )

        aligned = format_md.align_tables_in_text(text)

        self.assertIn('not a table | code', aligned)
        self.assertIn('| `x|y` | c   |', aligned)

    def test_reindent_csharp_ignores_braces_in_strings_and_comments(self) -> None:
        lines = [
            'if (true) {',
            'Console.WriteLine("// }");',
            '// {',
            '} else {',
            'Foo();',
            '}',
        ]

        reindented = format_md._reindent_csharp_block(lines)

        self.assertEqual(
            reindented,
            [
                'if (true) {',
                '    Console.WriteLine("// }");',
                '    // {',
                '} else {',
                '    Foo();',
                '}',
            ],
        )

    def test_fix_broken_tables_preserves_blank_line_before_non_table_content(self) -> None:
        original = '\n'.join([
            '| Name | Value |',
            '| --- | --- |',
            '| Alpha | 10 |',
            '',
            'Paragraph after the table.',
        ])

        updated = format_md.fix_broken_tables(original)

        self.assertIn('| Alpha | 10 |\n\nParagraph after the table.', updated)

    def test_process_file_moves_stray_closing_brace_inside_fenced_code_block(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo_root = self._create_temp_repo_root(temp_dir)
            file_path = repo_root / 'example.md'
            file_path.write_text(
                '# Title\n\n```csharp\n'
                '[Function("OrdersChanged")] public void Run([CosmosDBTrigger(\n'
                '    databaseName: "db", containerName: "orders")\n'
                '{\n'
                '    // process changedOrders\n'
                '```\n\n}\n\n```mermaid\ngraph TD\n```\n',
                encoding='utf-8',
            )

            changed = format_md.process_file(file_path, repo_root=repo_root)
            updated = file_path.read_text(encoding='utf-8')

        self.assertTrue(changed)
        self.assertIn('    // process changedOrders\n}\n```', updated)
        self.assertNotIn('```\n\n}\n\n```mermaid', updated)

    def test_process_file_collapses_blank_line_split_table_rows(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo_root = self._create_temp_repo_root(temp_dir)
            file_path = repo_root / 'example.md'
            file_path.write_text(
                '**Decision table:**\n\n'
                '| Workload shape                    | Recommended model       |\n'
                '| --------------------------------- | ----------------------- |\n'
                '| Steady, predictable traffic 24/7  | Provisioned (manual)    |\n'
                '| Predictable daily/weekly peaks    | Provisioned (autoscale) |\n\n'
                '| Spiky, unpredictable, low average | Serverless              |\n'
                '| Dev/test, prototypes, demos       | Serverless or free tier |\n'
                '| Needs multi-region writes         | Provisioned only        |\n',
                encoding='utf-8',
            )

            changed = format_md.process_file(file_path, repo_root=repo_root)
            updated = file_path.read_text(encoding='utf-8')

        self.assertTrue(changed)
        self.assertIn('| Spiky, unpredictable, low average | Serverless              |', updated)
        self.assertNotIn('\n\n| Spiky, unpredictable, low average', updated)

    def test_process_qa_file_normalizes_inline_short_answer_and_prefixed_labels(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo_root = self._create_temp_repo_root(temp_dir)
            file_path = repo_root / 'example.md'
            file_path.write_text(
                '# Title\n\n## Questions\n\n**AQ1. Why cache data?** **Short answer:** To reduce latency.\n',
                encoding='utf-8',
            )

            changed = format_md.process_qa_file(file_path, repo_root=repo_root)
            updated = file_path.read_text(encoding='utf-8')

        self.assertTrue(changed)
        self.assertIn('**1. Why cache data?**', updated)
        self.assertIn('**Answer:**', updated)
        self.assertIn('To reduce latency.', updated)
        self.assertNotIn('**Short answer:**', updated)

    def test_process_qa_file_preserves_multiple_choice_prompt_before_correct_answer(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo_root = self._create_temp_repo_root(temp_dir)
            file_path = repo_root / 'example.md'
            file_path.write_text(
                '# Title\n\n## Scenario\n\n**PQ1 (Scenario).** Which option is best?\n\n- A. Wrong\n- B. Right\n\n**Correct answer: B.**\n',
                encoding='utf-8',
            )

            format_md.process_qa_file(file_path, repo_root=repo_root)
            updated = file_path.read_text(encoding='utf-8')

        self.assertIn('**1. Which option is best?**', updated)
        self.assertIn('- A. Wrong', updated)
        self.assertIn('**Correct answer: B.**', updated)
        self.assertNotIn('**Answer:**\n\n- A. Wrong', updated)

    def test_process_qa_file_recovers_after_unclosed_fence_and_normalizes_later_short_answer(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo_root = self._create_temp_repo_root(temp_dir)
            file_path = repo_root / 'example.md'
            file_path.write_text(
                '# Title\n\n## Questions\n\n```text\nunfinished fence\n\n**Q2. What is RU?**\n\n**Short answer:** Request units.\n',
                encoding='utf-8',
            )

            format_md.process_qa_file(file_path, repo_root=repo_root)
            updated = file_path.read_text(encoding='utf-8')

        self.assertIn('**1. What is RU?**', updated)
        self.assertIn('**Answer:** Request units.', updated)

    def test_process_qa_file_moves_references_below_examples_and_removes_course_link(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo_root = self._create_temp_repo_root(temp_dir)
            file_path = repo_root / 'learning' / 'azure-cosmos-db' / 'practice.md'
            file_path.parent.mkdir(parents=True)
            file_path.write_text(
                '# Title\n\n'
                '## Questions\n\n'
                '**1. Why cache data?**\n\n'
                '**Answer:**\n\n'
                'Related learning: [Performance](./performance.md).\n\n'
                'Official Microsoft Learn: [Docs — Integrated cache](https://learn.microsoft.com/azure/cosmos-db/integrated-cache) '
                '| [Course — DP-420T00](https://learn.microsoft.com/en-us/training/courses/dp-420t00) '
                '| [Module — Implement integrated cache in Azure Cosmos DB for NoSQL](https://learn.microsoft.com/en-us/training/modules/implement-integrated-cache/).\n\n'
                '- A. Reduce repeated query cost\n'
                '- B. Increase document size\n\n'
                '**Correct answer: A.**\n\n'
                '**Why A is correct:**\n'
                '- Cache hits avoid repeated backend reads.\n\n'
                '```mermaid\n'
                'graph TD\n'
                '    A[Read] --> B[Cache]\n'
                '```\n\n'
                '---\n\n'
                '**2. What is latency?**\n\n'
                '**Answer:**\n\n'
                'A measure of response time.\n',
                encoding='utf-8',
            )

            changed = format_md.process_qa_file(file_path, repo_root=repo_root)
            updated = file_path.read_text(encoding='utf-8')

        self.assertTrue(changed)
        self.assertNotIn('[Course — DP-420T00]', updated)
        self.assertIn(
            '```\n\nRelated learning: [Performance](./performance.md).\n\n'
            'Official Microsoft Learn: [Docs — Integrated cache](https://learn.microsoft.com/azure/cosmos-db/integrated-cache) '
            '| [Module — Implement integrated cache in Azure Cosmos DB for NoSQL](https://learn.microsoft.com/en-us/training/modules/implement-integrated-cache/).\n\n'
            '---',
            updated,
        )

    def test_process_qa_file_renumbers_split_questions_locally_when_split_note_is_present(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo_root = self._create_temp_repo_root(temp_dir)
            file_path = repo_root / 'learning' / 'azure-cosmos-db' / '22b-dp-420-practice-design-and-implement-data-distribution.md'
            file_path.parent.mkdir(parents=True)
            file_path.write_text(
                '# Split file\n\n'
                '**Split note:** This file is part of the split version of `22-dp-420-certification-exam-practice.md`. '
                'Question numbering is preserved globally so cross-references such as `Q57` remain valid across files.\n\n'
                '## Questions\n\n'
                '**13. Which consistency feature applies?**\n\n'
                '**Answer:**\n\n'
                'Related learning: [Global Distribution](./09-global-distribution.md).\n\n'
                'Session tokens matter here.\n\n'
                '---\n\n'
                '**21. Which failover policy fits?**\n\n'
                '**Answer:**\n\n'
                'Automatic failover.\n',
                encoding='utf-8',
            )

            format_md.process_qa_file(file_path, repo_root=repo_root)
            updated = file_path.read_text(encoding='utf-8')

        self.assertIn('**1. Which consistency feature applies?** <a id="q13"></a>', updated)
        self.assertIn('**2. Which failover policy fits?** <a id="q21"></a>', updated)
        self.assertNotIn('**13. Which consistency feature applies?**', updated)
        self.assertNotIn('**21. Which failover policy fits?**', updated)

    def test_process_qa_file_adds_question_anchors_to_split_dp420_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo_root = self._create_temp_repo_root(temp_dir)
            file_path = repo_root / 'learning' / 'azure-cosmos-db' / '22b-dp-420-practice-design-and-implement-data-distribution.md'
            file_path.parent.mkdir(parents=True)
            file_path.write_text(
                '# Split file\n\n'
                '**Split note:** This file is part of the split version of `22-dp-420-certification-exam-practice.md`. '
                'Question numbering is preserved globally so cross-references such as `Q57` remain valid across files.\n\n'
                '## Questions\n\n'
                '**13. Which consistency feature applies?**\n\n'
                '**Answer:**\n\n'
                'Related learning: [Global Distribution](./09-global-distribution.md).\n\n'
                'Session tokens matter here.\n',
                encoding='utf-8',
            )

            format_md.process_qa_file(file_path, repo_root=repo_root)
            updated = file_path.read_text(encoding='utf-8')

        self.assertIn('**1. Which consistency feature applies?** <a id="q13"></a>', updated)

    def test_add_question_anchor_to_line_uses_passed_global_question_number(self) -> None:
        line = '**80. Which server-side mechanism is most appropriate?**'

        updated = format_md.add_question_anchor_to_line(line, 143)

        self.assertEqual(updated, '**80. Which server-side mechanism is most appropriate?** <a id="q143"></a>')

    def test_process_qa_file_links_q_references_across_split_dp420_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo_root = self._create_temp_repo_root(temp_dir)
            learning_root = repo_root / 'learning' / 'azure-cosmos-db'
            learning_root.mkdir(parents=True)

            target_file = learning_root / '22a-dp-420-practice-design-and-implement-data-models.md'
            target_file.write_text(
                '# Optimize\n\n'
                '**Split note:** This file is part of the split version of `22-dp-420-certification-exam-practice.md`. '
                'Question numbering is preserved globally so cross-references such as `Q57` remain valid across files.\n\n'
                '## Questions\n\n'
                '**1. What cache option helps?**\n\n'
                '**Answer:**\n\n'
                'Related learning: [Performance](./13-query-performance-optimization.md).\n\n'
                'Use integrated cache.\n',
                encoding='utf-8',
            )

            source_file = learning_root / '09-global-distribution-replication-consistency.md'
            source_file.write_text(
                '# Notes\n\n'
                '**1. Why and when would you distribute data across multiple Azure regions?**\n\n'
                '**Answer:** Regions help availability and latency (Q80).\n',
                encoding='utf-8',
            )

            format_md.process_qa_file(target_file, repo_root=repo_root)
            format_md.process_qa_file(source_file, repo_root=repo_root)

            updated_source = source_file.read_text(encoding='utf-8')

        self.assertIn('[Q80](22a-dp-420-practice-design-and-implement-data-models.md#q80)', updated_source)
        self.assertNotIn('`Q80`', updated_source)

    def test_process_learning_structure_file_normalizes_topics_heading_to_modules(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo_root = self._create_temp_repo_root(temp_dir)
            file_path = repo_root / 'learning' / 'azure-cosmos-db' / 'README.md'
            file_path.parent.mkdir(parents=True)
            file_path.write_text(
                '# Azure Cosmos DB\n\n'
                'Intro paragraph.\n\n'
                '## Topics\n\n'
                '1. [Foundations](./01-foundations.md)\n\n'
                '## Notes\n\n'
                '- Note\n',
                encoding='utf-8',
            )

            changed = format_md.process_learning_structure_file(file_path, repo_root=repo_root)
            updated = file_path.read_text(encoding='utf-8')

        self.assertTrue(changed)
        self.assertIn('## Modules', updated)
        self.assertNotIn('## Topics', updated)

    def test_process_learning_structure_file_inserts_filename_derived_h1_when_module_lacks_one(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo_root = self._create_temp_repo_root(temp_dir)
            file_path = repo_root / 'learning' / 'web-and-frontend' / '03-http-sse-and-modern-web-architecture.md'
            file_path.parent.mkdir(parents=True)
            file_path.write_text(
                '## Server-Sent Events (SSE)\n\n'
                '**1. What are Server-Sent Events?**\n\n'
                '**Answer:**\n\n'
                'A unidirectional HTTP stream.\n',
                encoding='utf-8',
            )

            changed = format_md.process_learning_structure_file(file_path, repo_root=repo_root)
            updated = file_path.read_text(encoding='utf-8')

        self.assertTrue(changed)
        self.assertTrue(updated.startswith('# HTTP SSE and Modern Web Architecture\n\n## Server-Sent Events (SSE)\n'))

    def test_validate_learning_markdown_structure_accepts_valid_path_readme_and_modules(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo_root = self._create_temp_repo_root(temp_dir)
            learning_root = repo_root / 'learning' / 'security'
            learning_root.mkdir(parents=True)
            (repo_root / 'learning' / 'README.md').write_text('# Learning\n', encoding='utf-8')
            (learning_root / 'README.md').write_text(
                '# Security\n\n'
                'Platform and application security topics.\n\n'
                '## Modules\n\n'
                '1. [Azure and Platform Security](./01-azure-and-platform-security.md)\n'
                '2. [Application Security](./02-dotnet-application-security.md)\n\n'
                '## Notes\n\n'
                '- Review regularly.\n',
                encoding='utf-8',
            )
            (learning_root / '01-azure-and-platform-security.md').write_text('# Azure and Platform Security\n', encoding='utf-8')
            (learning_root / '02-dotnet-application-security.md').write_text('# .NET Application Security\n', encoding='utf-8')

            violations = format_md.validate_learning_markdown_structure(repo_root)

        self.assertEqual(violations, [])

    def test_validate_learning_markdown_structure_reports_missing_readme_module_links(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo_root = self._create_temp_repo_root(temp_dir)
            learning_root = repo_root / 'learning' / 'security'
            learning_root.mkdir(parents=True)
            (repo_root / 'learning' / 'README.md').write_text('# Learning\n', encoding='utf-8')
            (learning_root / 'README.md').write_text(
                '# Security\n\n'
                'Platform and application security topics.\n\n'
                '## Modules\n\n'
                '1. [Azure and Platform Security](./01-azure-and-platform-security.md)\n\n'
                '## Notes\n\n'
                '- Review regularly.\n',
                encoding='utf-8',
            )
            (learning_root / '01-azure-and-platform-security.md').write_text('# Azure and Platform Security\n', encoding='utf-8')
            (learning_root / '02-dotnet-application-security.md').write_text('# .NET Application Security\n', encoding='utf-8')

            violations = format_md.validate_learning_markdown_structure(repo_root)

        self.assertEqual(len(violations), 1)
        self.assertIn('must list every module file exactly once in filename order', violations[0])

    def test_validate_learning_markdown_structure_reports_modules_missing_h1(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo_root = self._create_temp_repo_root(temp_dir)
            learning_root = repo_root / 'learning' / 'databases'
            learning_root.mkdir(parents=True)
            (repo_root / 'learning' / 'README.md').write_text('# Learning\n', encoding='utf-8')
            (learning_root / 'README.md').write_text(
                '# Databases\n\n'
                'Structured data systems.\n\n'
                '## Modules\n\n'
                '1. [Relational Databases and SQL](./01-relational-databases-and-sql.md)\n\n'
                '## Notes\n\n'
                '- Review joins.\n',
                encoding='utf-8',
            )
            (learning_root / '01-relational-databases-and-sql.md').write_text('## SQL\n', encoding='utf-8')

            violations = format_md.validate_learning_markdown_structure(repo_root)

        self.assertEqual(len(violations), 1)
        self.assertIn('module files must start with an H1 heading', violations[0])

    def test_fix_csharp_indentation_repairs_three_space_inner_indent(self) -> None:
        original = '\n'.join([
            '```csharp',
            'if (ready)',
            '{',
            '   Console.WriteLine("Hi");',
            '}',
            '```',
        ])

        updated = format_md.fix_csharp_indentation(original)

        self.assertIn('if (ready)', updated)
        self.assertIn('    Console.WriteLine("Hi");', updated)
        self.assertIn('\n}\n```', updated)

    def test_ensure_qa_separators_skips_heading_boundaries(self) -> None:
        original = '\n'.join([
            '## Questions',
            '',
            '**1. Why cache?**',
            '',
            '**Answer:**',
            '',
            'Because latency matters.',
        ])

        updated = format_md.ensure_qa_separators(original)

        self.assertNotIn('## Questions\n\n---\n\n**1. Why cache?**', updated)

    def test_renumber_questions_renumbers_all_questions_file_wide(self) -> None:
        text = '\n'.join([
            '## Questions',
            '',
            '**7. First question?**',
            '',
            '**Answer:**',
            '',
            'First answer.',
            '',
            '## More Questions',
            '',
            '**Q38. Referenced question?**',
            '',
            '**Answer:**',
            '',
            'Referenced answer.',
            '',
            '**9. Final question?**',
            '',
            '**Answer:**',
            '',
            'Final answer.',
        ])

        updated = format_md.renumber_questions(text)

        self.assertIn('**1. First question?**', updated)
        self.assertIn('**2. Referenced question?**', updated)
        self.assertIn('**3. Final question?**', updated)

    def test_iter_learning_qa_files_recurses_into_paths_and_excludes_readmes(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo_root = Path(temp_dir)
            learning_root = repo_root / 'learning'
            path_root = learning_root / 'security'
            career_root = learning_root / 'career-and-interviews'
            path_root.mkdir(parents=True)
            career_root.mkdir(parents=True)
            (learning_root / 'README.md').write_text('# Learning\n', encoding='utf-8')
            (path_root / 'README.md').write_text('# Security\n', encoding='utf-8')
            (path_root / '01-security-and-authentication.md').write_text('# Security\n', encoding='utf-8')
            (career_root / '01-career-and-interviews.md').write_text('# Career\n', encoding='utf-8')

            selected = format_md.iter_learning_qa_files(repo_root)

        self.assertEqual(
            [path.as_posix() for path in selected],
            [str((path_root / '01-security-and-authentication.md').as_posix())],
        )

    def test_resolve_cli_scope_can_target_learning_directory_only(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo_root = Path(temp_dir)
            (repo_root / '.git').mkdir()
            learning_root = repo_root / 'learning'
            docs_root = repo_root / 'docs'
            learning_root.mkdir()
            docs_root.mkdir()
            (learning_root / 'README.md').write_text('# Learning\n', encoding='utf-8')
            (learning_root / 'security.md').write_text('# Security\n', encoding='utf-8')
            (docs_root / 'guide.md').write_text('# Guide\n', encoding='utf-8')

            resolved_repo_root, markdown_files = format_md.resolve_cli_scope(repo_root, ['learning'])

        self.assertEqual(resolved_repo_root, repo_root.resolve())
        self.assertEqual(
            [path.name for path in markdown_files],
            ['README.md', 'security.md'],
        )

    def test_resolve_cli_scope_rejects_markdown_path_outside_current_repo_root(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            workspace_root = Path(temp_dir)
            repo_root = workspace_root / 'repo'
            other_repo_root = workspace_root / 'other-repo'
            (repo_root / '.git').mkdir(parents=True)
            (other_repo_root / '.git').mkdir(parents=True)
            (repo_root / 'learning').mkdir()
            outside_markdown = other_repo_root / 'outside.md'
            outside_markdown.write_text('# Outside\n', encoding='utf-8')

            resolve_scope = lambda: format_md.resolve_cli_scope(repo_root, [str(outside_markdown)])

            with self.assertRaises(ValueError):
                resolve_scope()

    def test_validate_managed_markdown_path_rejects_missing_markdown_target(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo_root = self._create_temp_repo_root(temp_dir)
            missing_file = repo_root / 'missing.md'

            with self.assertRaises(ValueError):
                format_md.validate_managed_markdown_path(missing_file, repo_root=repo_root)

    def test_discover_markdown_files_ignores_symlinked_markdown_outside_repo_root(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            workspace_root = Path(temp_dir)
            repo_root = workspace_root / 'repo'
            (repo_root / '.git').mkdir(parents=True)

            inside_markdown = repo_root / 'inside.md'
            inside_markdown.write_text('# Inside\n', encoding='utf-8')

            outside_markdown = workspace_root / 'outside.md'
            outside_markdown.write_text('# Outside\n', encoding='utf-8')

            symlink_path = repo_root / 'linked-outside.md'
            try:
                symlink_path.symlink_to(outside_markdown)
            except (NotImplementedError, OSError) as error:
                self.skipTest(f'Symlinks unavailable: {error}')

            discovered = format_md.discover_markdown_files(repo_root)

        self.assertIn(inside_markdown.resolve(), discovered)
        self.assertNotIn(outside_markdown.resolve(), discovered)

    def test_get_trusted_repo_markdown_path_rejects_untracked_markdown_target(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo_root = self._create_temp_repo_root(temp_dir)

            with tempfile.TemporaryDirectory() as outside_dir:
                outside_markdown = Path(outside_dir) / 'outside.md'
                outside_markdown.write_text('# Outside\n', encoding='utf-8')

                with self.assertRaises(ValueError):
                    format_md.get_trusted_repo_markdown_path(outside_markdown, repo_root=repo_root)


class FormatMarkdownPackagingTests(unittest.TestCase):
    def test_console_entry_point_target_is_callable(self) -> None:
        self.assertTrue(callable(format_md.main))

    def test_pyproject_declares_format_md_console_script(self) -> None:
        project_root = Path(__file__).resolve().parents[1]
        pyproject_text = (project_root / 'pyproject.toml').read_text(encoding='utf-8')

        self.assertIn('[project.scripts]', pyproject_text)
        self.assertIn('format-md = "format_md:main"', pyproject_text)
        self.assertIn('py-modules = ["format_md"]', pyproject_text)

    def test_install_script_exists_is_executable_and_well_formed(self) -> None:
        project_root = Path(__file__).resolve().parents[1]
        install_script = project_root / 'install.sh'

        self.assertTrue(install_script.is_file())
        self.assertTrue(install_script.stat().st_mode & 0o111)
        script_text = install_script.read_text(encoding='utf-8')
        self.assertTrue(script_text.startswith('#!/usr/bin/env bash'))
        self.assertIn('set -euo pipefail', script_text)

    def test_install_script_passes_bash_syntax_check(self) -> None:
        bash = shutil.which('bash')
        if bash is None:
            self.skipTest('bash is not available')
        project_root = Path(__file__).resolve().parents[1]
        install_script = project_root / 'install.sh'

        result = subprocess.run([bash, '-n', str(install_script)], capture_output=True, text=True)

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_shim_loads_implementation_module(self) -> None:
        project_root = Path(__file__).resolve().parents[1]
        shim_path = project_root / 'format-md.py'
        shim_spec = importlib.util.spec_from_file_location('format_md_shim', shim_path)
        assert shim_spec is not None and shim_spec.loader is not None
        shim = importlib.util.module_from_spec(shim_spec)
        shim_spec.loader.exec_module(shim)

        loaded = shim.load_format_md_module()

        self.assertTrue(callable(loaded.main))
        self.assertTrue(callable(loaded.align_table))


if __name__ == '__main__':
    unittest.main()
