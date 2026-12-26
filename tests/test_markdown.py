import unittest

from loresift.markdown import parse_markdown


class MarkdownTests(unittest.TestCase):
    def test_frontmatter_and_source_locations(self):
        lines = [
            "\ufeff---", "title: 安装指南", "aliases: [IDE 配置, 编辑器]",
            'tags: ["#开发", 开发/配置]', "---", "# IDEA", "## 启动",
            "通过 [[开发/运行#终端|控制台]] 打开。 #本地/前端", "",
            "## 键位", "切换为 **Eclipse**。",
        ]
        doc = parse_markdown("\r\n".join(lines), obsidian=True)
        self.assertEqual(doc.title, "安装指南")
        self.assertEqual(doc.aliases, ["IDE 配置", "编辑器"])
        self.assertEqual(doc.tags, ["开发", "开发/配置"])
        first, second = doc.blocks
        self.assertEqual((first.heading, first.start, first.end), ("IDEA > 启动", 8, 8))
        self.assertEqual(first.text, lines[7])
        self.assertEqual(first.keywords.split(), ["开发/运行", "终端", "控制台", "本地/前端"])
        self.assertEqual((second.heading, second.start, second.text), ("IDEA > 键位", 11, lines[10]))
        self.assertEqual(second.keywords, "")

    def test_markdown_lists_tables_fences_and_headings(self):
        text = (
            "Example\n=======\n\n### Notes\n"
            "- a\n- b\n\n| Name | Count |\n| --- | --- |\n| Foo | 1 |\n\n"
            "```md\n# Not a heading\n[[Example]] #unused\n```\n\n"
            "Still notes\n\n## Next\nEnd\n"
        )
        doc = parse_markdown(text, obsidian=True)
        self.assertEqual(doc.title, "Example")
        self.assertEqual([(b.start, b.end) for b in doc.blocks],
                         [(5, 6), (8, 10), (12, 15), (17, 17), (20, 20)])
        self.assertEqual(doc.blocks[2].keywords, "")
        self.assertEqual(doc.blocks[3].heading, "Example > Notes")
        self.assertEqual(doc.blocks[4].heading, "Example > Next")
        for block in doc.blocks:
            self.assertEqual(block.text, "\n".join(text.splitlines()[block.start - 1:block.end]))

    def test_markdown_mode_and_empty_sections(self):
        self.assertEqual(parse_markdown("", obsidian=False).blocks, [])
        doc = parse_markdown("# First\n\n## Notes\n[[file]] #tag\n## Empty", obsidian=False)
        first, second = doc.blocks
        self.assertEqual(first.keywords, "")
        self.assertEqual((second.start, second.text), (5, "## Empty"))
        self.assertEqual(parse_markdown("Plain text", obsidian=False).title, "")

    def test_invalid_metadata_does_not_hide_the_body(self):
        doc = parse_markdown("---\ntags: [oops\n---\n# Title\nBody", obsidian=True)
        self.assertEqual(doc.tags, [])
        self.assertEqual(doc.title, "Title")
        self.assertEqual(doc.blocks[0].start, 5)

    def test_long_prose_split_on_lines_then_within_oversized_line(self):
        text = "\n".join(["# 长文", "甲" * 800, "乙" * 800, "丙" * 3200])
        blocks = parse_markdown(text, obsidian=False).blocks
        self.assertEqual([b.start for b in blocks[:2]], [2, 3])
        self.assertTrue(all(b.start == b.end == 4 for b in blocks[2:]))
        self.assertEqual(blocks[2].text + "".join(b.text[32:] for b in blocks[3:]), "丙" * 3200)
        self.assertTrue(all(len(b.text) <= 1200 for b in blocks))
