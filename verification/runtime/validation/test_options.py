import unittest

from verification.runtime.validation.options import difference


class ListingTest(unittest.TestCase):
    listing = '''public class example.Check {
  public static final boolean valid();
    descriptor: ()Z
    Code:
       0: ldc           #9                  // String #1
       2: invokestatic  #10                 // Method test:(Ljava/lang/String;)Z
       5: ireturn'''

    def test_pool_position_is_not_the_referenced_value(self):
        renumbered = self.listing.replace('#9 ', '#19').replace('#10 ', '#105')
        self.assertEqual('pool_indices_only_in_listing', difference(self.listing, renumbered))
        changed = renumbered.replace('String #1', 'String #2')
        self.assertEqual('code_listing_differs', difference(self.listing, changed))

    def test_wider_instruction_is_not_just_index_renumbering(self):
        wider = self.listing.replace('ldc ', 'ldc_w ').replace('#9 ', '#269 ')
        self.assertEqual('code_listing_differs', difference(self.listing, wider))

    def test_modifier_change_survives_equal_descriptor_and_code(self):
        self.assertEqual('declarations_differ', difference(self.listing, self.listing.replace('final ', '')))

    def test_same_displayed_name_does_not_hide_a_descriptor_change(self):
        other = self.listing.replace('descriptor: ()Z', 'descriptor: ()I')
        self.assertEqual('declarations_differ', difference(self.listing, other))
