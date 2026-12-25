import unittest

from goveelights.output import MemoryOutput, MultiOutput


class MultiOutputTests(unittest.TestCase):
    def test_multi_output_routes(self):
        class G(MemoryOutput):
            devices = {}
        g, other = G(), MemoryOutput()
        m = MultiOutput(g, {"cloud-mac": other})
        m.start(force=True)
        m.send_frame("govee-mac", [(1, 2, 3)])
        m.send_frame("cloud-mac", [(4, 5, 6)])
        self.assertIn("govee-mac", g.frames)
        self.assertIn("cloud-mac", other.frames)
        self.assertNotIn("cloud-mac", g.frames)


if __name__ == "__main__":
    unittest.main()
