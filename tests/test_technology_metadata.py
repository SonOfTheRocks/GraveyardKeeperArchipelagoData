import unittest

from . import validation

def load_json_data(name):
    return validation._load(validation.ROOT / name)


class TestTechnologyMetadata(unittest.TestCase):

    def test_tutorial_technologies_have_only_three_unlocks(self):
        for game_id in ("First slice", "Grave plate", "Iron"):
            technology = load_json_data("technologies.json")[game_id]
            self.assertEqual(3, len(technology["locations"]))
            self.assertNotIn("quest_reward", technology)
            self.assertTrue(technology["quest_unlock"])

    def test_each_recipe_item_has_three_active_checks(self):
        technologies = load_json_data("technologies.json")
        books = {key: value for key, value in technologies.items() if "recipe_item" in value}
        self.assertEqual(26, len(books))
        self.assertEqual(26, len({value["recipe_item"] for value in books.values()}))
        active = {label for technology in technologies.values() for label in technology["locations"]}
        self.assertEqual(552, len(active))
        for technology in books.values():
            self.assertEqual(3, len(set(technology["locations"]) & active))
        self.assertEqual("recipe_2min", books["2min"]["recipe_item"])
        self.assertIn("Advanced gravestones", books)
        self.assertNotIn("tech_bag_alchemy", books)

    def test_self_researched_technologies_keep_three_checks(self):
        ordinary = [technology for technology in load_json_data("technologies.json").values()
                    if technology.get("manual_research")
                    or not {"recipe_item", "quest_reward", "quest_unlock"} & technology.keys()]
        self.assertEqual(132, len(ordinary))
        self.assertTrue(all(len(technology["locations"]) == 3 for technology in ordinary))

    def test_direct_quest_unlocks_keep_the_existing_research_checks(self):
        technologies = load_json_data("technologies.json")
        for game_id, prefix in (
            ("Jelly", "Jelly"), ("Vegetable dishes", "Vegetable Dishes"),
            ("Fish", "Fish Dishes"), ("French cuisine", "Egg Dishes"),
            ("Honey cake", "Honey Cake"), ("tech_bag_alchemy", "Alchemists Bag"),
        ):
            with self.subTest(game_id=game_id):
                technology = technologies[game_id]
                self.assertTrue(technology["quest_unlock"])
                self.assertEqual([f"{prefix} - Unlock {index}" for index in range(1, 4)],
                                 technology["locations"])

    def test_native_parent_ids_exist_and_do_not_form_a_cycle(self):
        technologies = load_json_data("technologies.json")
        def visit(game_id, path):
            self.assertNotIn(game_id, path)
            for parent in technologies[game_id]["parents"]:
                self.assertIn(parent, technologies)
                visit(parent, path | {game_id})
        for game_id in technologies:
            visit(game_id, set())

    def test_spiritualism_labels_keep_existing_special_case(self):
        technologies = load_json_data("technologies.json")
        self.assertNotEqual(technologies["Stone gravestones"]["locations"],
                            technologies["soul_stone_fences"]["locations"])
