"""Select whole paragraphs from reprise for the fourth draft using audition's reading procedure."""
import audition


def process(cases, args, runner=None):
    return audition._process(cases, args, runner, method="sift")


if __name__ == "__main__":
    audition._main(__doc__, process)
