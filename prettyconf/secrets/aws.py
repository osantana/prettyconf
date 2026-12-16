try:
    import boto3
except ImportError:
    boto3 = None  # ty: ignore[invalid-assignment]

from .base import AbstractSecret


def create_client():
    if not boto3:
        raise RuntimeError('AwsSecret requires [aws] feature. Please install it: "pip install prettyconf[aws]"')

    return boto3.client('secretsmanager')


class AwsSecret(AbstractSecret):
    def __init__(self, secret_id, get_client=create_client):
        super().__init__(secret_id, get_client)

    def read(self) -> str:
        response = self.get_client().get_secret_value(SecretId=self.secret_id)
        if 'SecretString' in response:
            return response['SecretString']

        return self._decode(response['SecretBinary'])
