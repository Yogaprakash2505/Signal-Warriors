from config.settings import get_client, provider_label


def main():
    with get_client() as client:
        print(f"Models for {provider_label()}:")
        for model in client.models.list():
            print(model.id)


if __name__ == "__main__":
    main()
