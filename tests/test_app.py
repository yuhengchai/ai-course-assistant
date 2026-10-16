import importlib.util
from pathlib import Path
from unittest.mock import patch
import unittest

HAS_STREAMLIT = importlib.util.find_spec('streamlit') is not None
if HAS_STREAMLIT:
    from streamlit.testing.v1 import AppTest


@unittest.skipUnless(HAS_STREAMLIT, 'Optional UI dependencies are not installed')
class StudyAppTests(unittest.TestCase):
    def setUp(self):
        self.app_path = Path(__file__).resolve().parents[1] / 'app.py'
        self.hits = [{'source_file': 'test_original.txt', 'pdf_page': 1,
                      'text': 'Original synthetic evidence for interface testing, not course material.', 'score': 0.8}]

    def app(self):
        return AppTest.from_file(str(self.app_path), default_timeout=15).run()

    def test_initial_page_does_not_call_retrieval_or_generator(self):
        with patch('course_assistant.app_service.StudyService.retrieve') as retrieve:
            with patch('course_assistant.app_service.StudyService.generate') as generate:
                app = self.app()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(app.radio(key='source').value, '课程讲义（真实资料）')
        retrieve.assert_not_called()
        generate.assert_not_called()

    def test_real_course_generation_disabled_until_explicit_consent(self):
        with patch('course_assistant.app_service.StudyService.retrieve', return_value=self.hits):
            with patch('course_assistant.app_service.StudyService.generate') as generate:
                app = self.app()
                app.button[0].click().run()
                self.assertEqual(len(app.exception), 0)
                self.assertTrue(app.button(key='generate_answer').disabled)
                app.checkbox(key='course_cloud_consent').check().run()
                self.assertFalse(app.button(key='generate_answer').disabled)
                generate.assert_not_called()

    def test_switching_material_source_clears_old_evidence(self):
        with patch('course_assistant.app_service.StudyService.retrieve', return_value=self.hits):
            app = self.app()
            app.button[0].click().run()
            self.assertTrue(app.session_state['retrieval']['hits'])
            app.radio(key='source').set_value('原创样例（功能测试）').run()
            self.assertEqual(len(app.exception), 0)
            self.assertNotIn('retrieval', app.session_state)
            self.assertFalse(any('test_original.txt' in element.value for element in app.text))

    def test_generation_requires_button_and_displays_claim_with_original_quote(self):
        result = {'mode': 'generated', 'source': 'demo', 'question': '二手数据有什么优点和限制？',
                  'selected_provider': 'codex', 'selected_model': 'synthetic_test_only',
                  'answer': {'status': 'partial', 'statements': [
                      {'text': '用于界面测试的结论。', 'citations': [{'source_id': 'S1',
                       'source_file': 'test_original.txt', 'location': {'kind': 'paragraph', 'number': 1},
                       'quote': self.hits[0]['text']}]}], 'limitations': '合成样例，不是模型验证结果。'}}
        with patch('course_assistant.app_service.StudyService.retrieve', return_value=self.hits):
            with patch('course_assistant.app_service.StudyService.generate', return_value=result) as generate:
                app = self.app()
                app.radio(key='source').set_value('原创样例（功能测试）').run()
                app.button[0].click().run()
                generate.assert_not_called()
                app.button(key='generate_answer').click().run()
                self.assertEqual(len(app.exception), 0)
                generate.assert_called_once()
                self.assertTrue(any('用于界面测试的结论' in element.value for element in app.markdown))
                self.assertTrue(any(self.hits[0]['text'] in element.value for element in app.text))

    def test_progress_page_distinguishes_verified_and_pending_work(self):
        app = self.app()
        app.radio(key='page').set_value('项目进度').run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any('幻觉' in element.value for element in app.info))

    def test_changing_question_clears_old_results_and_searches_new_question(self):
        other_hits = [{**self.hits[0], 'source_file': 'different_topic.txt', 'pdf_page': 2}]
        with patch('course_assistant.app_service.StudyService.retrieve', side_effect=[self.hits, other_hits]) as retrieve:
            with patch('course_assistant.app_service.StudyService.generate') as generate:
                app = self.app()
                app.button(key='search_evidence').click().run()
                app.checkbox(key='course_cloud_consent').check().run()
                app.session_state['generated'] = {'old_answer': True}
                app.text_area(key='question').set_value('创业者有哪些特征？').run()
                self.assertEqual(len(app.exception), 0)
                self.assertNotIn('retrieval', app.session_state)
                self.assertNotIn('generated', app.session_state)
                self.assertFalse(app.checkbox(key='course_cloud_consent').value)
                self.assertFalse(any('test_original.txt' in item.label for item in app.expander))
                self.assertEqual(retrieve.call_count, 1)
                app.button(key='search_evidence').click().run()
                self.assertEqual(len(app.exception), 0)
                self.assertEqual(app.session_state['retrieval']['question'], '创业者有哪些特征？')
                self.assertEqual(app.session_state['retrieval']['hits'][0]['source_file'], 'different_topic.txt')
                self.assertEqual(retrieve.call_args.args[0], '创业者有哪些特征？')
                generate.assert_not_called()


if __name__ == '__main__':
    unittest.main()
