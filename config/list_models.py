from config.settings import get_openai_client


def main():
    with get_openai_client() as client:
        for model in client.models.list().data:
            print(model.id)


if __name__ == "__main__":
    main()
