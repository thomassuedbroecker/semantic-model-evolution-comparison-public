# SPDX-License-Identifier: Apache-2.0
"""Each native-suite counterexample violates the baseline contract."""
import unittest

from common.model import ValidationError, validate
from lab0_acceptance import invalid_batches, load


class Lab0CounterexampleTests(unittest.TestCase):
    def test_all_counterexamples_invalid_and_fixture_unchanged(self):
        ontology = load('data/ontologies/1.0.0.json')
        data = load('data/states/S0.json')
        for case, candidate in invalid_batches(data):
            with self.subTest(case=case), self.assertRaises(ValidationError):
                validate(ontology, candidate)
        self.assertEqual(data, load('data/states/S0.json'))
