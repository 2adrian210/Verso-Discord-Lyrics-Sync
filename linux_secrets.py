"""Tokens remain in the desktop Secret Service; account JSON stores references."""
import uuid

PREFIX = b'verso-secret-service:'


def protect(data, decrypt=False, reference=None):
    try:
        from keyring.backends.SecretService import Keyring
        keyring = Keyring()
        if decrypt:
            if not data.startswith(PREFIX):
                raise OSError('Esta conta precisa ser vinculada novamente no Linux.')
            reference = data[len(PREFIX):].decode('ascii')
            token = keyring.get_password('Verso Discord', reference)
            if token is None:
                raise OSError('Conta não encontrada no chaveiro do sistema.')
            return token.encode('utf-8')
        reference = reference or uuid.uuid4().hex
        keyring.set_password('Verso Discord', reference, data.decode('utf-8'))
        return PREFIX + reference.encode('ascii')
    except OSError:
        raise
    except Exception as error:
        raise OSError('Desbloqueie o chaveiro do sistema (Secret Service) para conectar a conta.') from error
