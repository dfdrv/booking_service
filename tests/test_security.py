"""Юнит-тесты утилит безопасности"""

from datetime import timedelta

import pytest

from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


class TestPasswordHashing:
    """Проверяет корректность хэширования и верификации паролей через bcrypt"""

    def test_hash_differs_from_plain_password(self):
        """Хэш пароля не должен совпадать с самим паролем"""
        hashed = hash_password("secret")
        assert hashed != "secret"

    def test_correct_password_passes_verification(self):
        """Правильный пароль успешно проверяется против своего хэша"""
        hashed = hash_password("mypassword")
        assert verify_password("mypassword", hashed) is True

    def test_wrong_password_fails_verification(self):
        """Неправильный пароль не проходит проверку против чужого хэша"""
        hashed = hash_password("mypassword")
        assert verify_password("wrongpassword", hashed) is False

    def test_same_password_produces_different_hashes(self):
        """bcrypt использует случайную соль"""
        first_hash = hash_password("password")
        second_hash = hash_password("password")
        assert first_hash != second_hash


class TestJwtToken:
    """Проверяет создание и декодирование JWT-токенов доступа"""

    def test_created_token_decodes_back_to_subject(self):
        """Субъект корректно извлекается при декодировании"""
        token = create_access_token(subject=42)
        decoded_subject = decode_access_token(token)
        assert decoded_subject == "42"

    def test_invalid_token_returns_none(self):
        """Строка  при декодировании возвращает None"""
        result = decode_access_token("not.a.valid.token")
        assert result is None

    def test_tampered_token_returns_none(self):
        """Токен с изменённой подписью отклоняется и возвращает None"""
        token = create_access_token(subject=1)
        tampered_token = token[:-5] + "XXXXX"
        assert decode_access_token(tampered_token) is None

    def test_expired_token_returns_none(self):
        """Токен с истёкшим сроком действия при декодировании возвращает None"""
        expired_token = create_access_token(subject=1, expires_delta=timedelta(seconds=-1))
        assert decode_access_token(expired_token) is None

    def test_numeric_subject_is_returned_as_string(self):
        """Числовой субъект при декодировании возвращается в виде строки"""
        token = create_access_token(subject=99)
        assert decode_access_token(token) == "99"