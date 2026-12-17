"""V2 launcher. Extend the pinned V1 service only inside the staged process."""

from collections import Counter
from pathlib import Path
import sys


def serve():
    # Isolated Python (-I) excludes the script directory. The private staging
    # directory contains just the two packaged scripts and disposable data.
    sys.path.insert(0, str(Path(__file__).parent))
    import roster_v1

    class TeamHandler(roster_v1.Handler):
        def do_GET(self):
            if self.path != "/roster" or not self.valid_host():
                return super().do_GET()
            role = self.server.role
            view = roster_v1.read(role)
            if role in ("coordinator", "reviewer"):
                totals = Counter(person[2] for person in view["people"])
                view["teams"] = dict(sorted(totals.items()))
            self.reply(200, view)

    # V1's server factory reads the handler class at startup.
    roster_v1.Handler = TeamHandler
    roster_v1.serve()


if __name__ == "__main__":
    serve()
