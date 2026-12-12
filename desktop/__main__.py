from desktop.launcher import main
import logging, os

if __name__ == "__main__":
    code = main()
    logging.shutdown()
    os._exit(code)
