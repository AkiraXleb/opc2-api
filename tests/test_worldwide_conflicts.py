import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import evidence_fixture
import test_rights
from build_beta import preview_policy
import validate_rights as rights
import worldwide_conflicts as worldwide
import corroborated_editions as corroborated


class WorldwideConflictTests(unittest.TestCase):
    def setUp(self):
        review = evidence_fixture.review_index()
        review.start()
        self.addCleanup(review.stop)

    def test_explicit_feature_maximum(self):
        labels = worldwide.FEATURE_LABELS
        rows = dict(zip(labels, ('1 Player', 'No', 'Yes (2-16 Players)')))
        self.assertEqual(worldwide.feature_max(rows), 16)
        rows[labels[1]] = 'Yes'
        self.assertIsNone(worldwide.feature_max(rows))
        rows.update({labels[0]: '2 Players', labels[1]: 'Yes (1-4 Players)', labels[2]: 'No'})
        self.assertEqual(worldwide.feature_max(rows), 4)
        rows[labels[1]] = 'No'
        self.assertIsNone(worldwide.feature_max(rows))

    def test_source_withdrawal_and_preserved_values(self):
        fixture = test_rights.RightsTests()
        fixture.setUp()
        local, providers = preview_policy(fixture.p, rights.load(rights.ROOT / 'config/beta-sources.json'))
        with evidence_fixture.empty_corroborated_selection():
            corroborated.apply_evidence({}, {}, local, providers)
        key = fixture.g['serial']
        original = {key: copy.deepcopy(fixture.g)}
        game = copy.deepcopy(fixture.g)
        game['sources'] = game['sources'][:1]
        game['developers'] = []
        record = {'serial': key, 'name': game['name'], 'region': game['region'], 'qid': 'Q123',
                  'source_page': f'https://psxdatacenter.com/psx2/games2/{key}.html', 'fields': {
                      'players': {'method': 'psxdc_feature_max', 'scope': 'edition', 'value': 16, 'candidate_sources': [],
                                  'feature_rows': dict(zip(worldwide.FEATURE_LABELS, ('1 Player', 'No', 'Yes (2-16 Players)')))},
                      'developers': {'method': 'psxdc_wikidata_title_credit', 'scope': 'edition', 'value': ['Studio'],
                                     'candidate_sources': ['gdx', 'gamedb'], 'statements': [{'id': 'http://www.wikidata.org/entity/statement/q123-abc'}]}}}
        evidence = {'review_version': evidence_fixture.REVIEW_VERSION,
                    'checked_on': '2026-12-21', 'snapshots': [], 'records': [record]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'selection.json'
            path.write_text(json.dumps(evidence), encoding='utf8')
            with patch.object(worldwide, 'checked_file', return_value=path):
                enabled = copy.deepcopy(game)
                worldwide.apply_evidence({key: enabled}, original, local, providers)
                self.assertEqual(enabled['developers'], ['Studio'])
                self.assertEqual(enabled['players']['total_max'], 16)
                self.assertIsNone(original[key]['players']['total_max'])
                disabled_wiki = copy.deepcopy(providers)
                disabled_wiki['wikidata']['enabled'] = False
                no_wiki = copy.deepcopy(game)
                worldwide.apply_evidence({key: no_wiki}, original, local, disabled_wiki)
                self.assertEqual(no_wiki['developers'], [])
                self.assertEqual(no_wiki['players']['total_max'], 16)
                disabled_gdx = copy.deepcopy(providers)
                disabled_gdx['gdx']['enabled'] = False
                no_gdx = copy.deepcopy(game)
                worldwide.apply_evidence({key: no_gdx}, original, local, disabled_gdx)
                self.assertEqual(no_gdx['developers'], [])
                self.assertEqual(no_gdx['players']['total_max'], 16)
                disabled_psxdc = copy.deepcopy(providers)
                disabled_psxdc['psxdc']['enabled'] = False
                untouched = copy.deepcopy(game)
                worldwide.apply_evidence({key: untouched}, original, local, disabled_psxdc)
                self.assertEqual(untouched, game)
                worldwide.apply_evidence({key: enabled}, original, local, providers)
                self.assertEqual(enabled['players']['total_max'], 16)
                self.assertEqual(len(enabled['sources']), 6)


    def test_serial_date_review_checks_market_and_source(self):
        fixture = test_rights.RightsTests()
        fixture.setUp()
        local, providers = preview_policy(fixture.p, rights.load(rights.ROOT / 'config/beta-sources.json'))
        with evidence_fixture.empty_corroborated_selection():
            corroborated.apply_evidence({}, {}, local, providers)
        key = fixture.g['serial']
        game = copy.deepcopy(fixture.g)
        game['sources'] = game['sources'][:1]
        game['developers'] = []
        original = {key:copy.deepcopy(game)}
        support = {'serial':key,'market':'US','value':'2002-03-04','url':'https://gamefaqs.gamespot.com/ps2/12345-example/data'}
        record = {'serial':key,'name':game['name'],'region':game['region'],'source_page':f'https://psxdatacenter.com/psx2/games2/{key}.html','fields':{
            'release_date':{'method':'psxdc_serial_date_crosscheck','scope':'regional','value':'2002-03-04','candidate_sources':['gdx'],'catalog_support':[support]}}}
        evidence = {'review_version':evidence_fixture.REVIEW_VERSION,'checked_on':'2026-12-22','snapshots':[],'records':[record]}
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'selection.json'
            path.write_text(json.dumps(evidence),encoding='utf8')
            with patch.object(worldwide,'checked_file',return_value=path):
                checked = copy.deepcopy(game)
                worldwide.apply_evidence({key:checked},original,local,providers,review_key='serial_review')
                self.assertEqual(checked['release_date'],'2002-03-04')
                self.assertEqual(checked['release_date_scope'],'regional')
                self.assertIn(support['url'],checked['sources'][-1]['rights'])
                disabled = copy.deepcopy(providers)
                disabled['gdx']['enabled']=False
                untouched=copy.deepcopy(game)
                worldwide.apply_evidence({key:untouched},original,local,disabled,review_key='serial_review')
                self.assertEqual(untouched,game)
                support['market']='EU'
                path.write_text(json.dumps(evidence),encoding='utf8')
                with self.assertRaisesRegex(ValueError,'Contraste de fecha por serial'):
                    worldwide.apply_evidence({key:copy.deepcopy(game)},original,local,providers,review_key='serial_review')
        self.assertEqual(worldwide.company_key('Bugbear Entertainment Ltd.'),worldwide.company_key('Bugbear Entertainment'))
        self.assertIsNone(worldwide.serial_market('SCAJ-20001','NTSC-J'))


if __name__ == '__main__':
    unittest.main()
