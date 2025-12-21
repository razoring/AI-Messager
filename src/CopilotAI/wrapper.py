import base64
import json
import requests
import time


class TokenManager:
    def __init__(self, file_path):
        self.token = None
        self.token_expiry = 0  # Unix timestamp
        self.file_path = file_path + '.cop'
        self.encryption_key = 78789899
  

    def encrypt(self, text):
        """Encrypt text using simple XOR cipher"""
        encrypted = []
        text = text.encode('utf8')
        for item in [str(text[i]) for i in range(len(text))]:
            if len(item) == 2:
                item = "0" + item
            encrypted.append(item)
        obj = "".join(encrypted)[::-1]
        return base64.b64encode(obj.encode('utf8')).decode('utf8').replace("=", "")
        
    def decrypt(self, text):
        """Decrypt text using simple XOR cipher"""
        try:
            text = base64.b64decode(text + '==').decode('utf8')[::-1]
            decrypted = []
            for i in range(0, len(text), 3):
                chunk = text[i:i+3]
                if len(chunk) == 3:
                    if chunk.startswith('0'):
                        chunk = chunk[1:]
                    decrypted.append(chr(int(chunk)))
            return ''.join(decrypted)
        except Exception as e:
            print(f'Decryption failed: {e}')
            return None

    def get_token(self):
        # If token is valid, return it
        if self.token and not self.is_token_invalid(self.token):
            return self.token

        # Otherwise, refresh token
        while True:
            try:
                with open(self.file_path, 'r') as f:
                    access_token = self.decrypt(f.read())
                    break
            except FileNotFoundError:
                self.login()
        resp = requests.get(
            'https://api.github.com/copilot_internal/v2/token',
            headers={
                'authorization': f'token {access_token}',
                'editor-version': 'Neovim/0.6.1',
                'editor-plugin-version': 'copilot.vim/1.16.0',
                'user-agent': 'GithubCopilot/1.155.0'
            }
        )
        resp_json = resp.json()
        self.token = resp_json.get('token')
        # Try to extract expiry from token string, if present
        exp = self.extract_exp_value(self.token)
        if exp:
            self.token_expiry = exp
        return self.token

    def login(self):
        resp = requests.post(
            'https://github.com/login/device/code',
            headers={
                'accept': 'application/json',
                'editor-version': 'Neovim/0.6.1',
                'editor-plugin-version': 'copilot.vim/1.16.0',
                'content-type': 'application/json',
                'user-agent': 'GithubCopilot/1.155.0',
                'accept-encoding': 'gzip,deflate,br'
            },
            data='{"client_id":"Iv1.b507a08c87ecfe98","scope":"read:user"}'
        )
        resp_json = resp.json()
        device_code = resp_json.get('device_code')
        user_code = resp_json.get('user_code')
        verification_uri = resp_json.get('verification_uri')
        print(f'Please visit {verification_uri} and enter code {user_code} to authenticate.')
        while True:
            time.sleep(5)
            resp = requests.post(
                'https://github.com/login/oauth/access_token',
                headers={
                    'accept': 'application/json',
                    'editor-version': 'Neovim/0.6.1',
                    'editor-plugin-version': 'copilot.vim/1.16.0',
                    'content-type': 'application/json',
                    'user-agent': 'GithubCopilot/1.155.0',
                    'accept-encoding': 'gzip,deflate,br'
                },
                data=f'{{"client_id":"Iv1.b507a08c87ecfe98","device_code":"{device_code}","grant_type":"urn:ietf:params:oauth:grant-type:device_code"}}'
            )
            resp_json = resp.json()
            access_token = resp_json.get('access_token')
            if access_token:
                break
        with open(self.file_path, 'w') as f:
            f.write(self.encrypt(access_token))
        print('Authentication success!')

    def is_token_invalid(self, token):
        # If token is None or expired, return True
        if token is None:
            return True
        exp = self.extract_exp_value(token)
        if exp is None:
            return False  # If no exp, assume valid
        if exp <= time.time():
            return True
        return False

    def extract_exp_value(self, token):
        # Try to extract exp from token string (format: ...;exp=TIMESTAMP;...)
        if not token:
            return None
        pairs = token.split(';')
        for pair in pairs:
            if '=' in pair:
                key, value = pair.split('=', 1)
                if key.strip() == 'exp':
                    try:
                        return int(value.strip())
                    except Exception:
                        return None
        return None

    # No thread or timer: just check/refresh on demand

class CopilotClient:
    def __init__(self, file_path):
        self.token_manager = TokenManager(file_path)

    def make_copilot_request(self, token, messages, model):
        return requests.post(
            'https://api.individual.githubcopilot.com/chat/completions',
            headers={
                'Authorization': f'Bearer {token}',
                'Content-Type': 'application/json',
                'Accept': 'application/json',
                'Editor-Version': 'vscode/1.95.3',
                'Editor-Plugin-Version': 'copilot-chat/0.22.4',
                'Openai-Intent': 'conversation-panel',
                'X-Github-Api-Version': '2023-07-07'
            },
            json={
                'messages': messages,
                'model': model,
                'temperature': 0,
                'max_tokens': 9999999,
                'stream': True,
                'n': 1
            },
            stream=True,
            timeout=30
        )

    def create_chat(self, model, messages=[]):
        # On every call, check if token is valid, refresh if needed
        token = self.token_manager.get_token()
        try:
            resp = self.make_copilot_request(token, messages, model)
            resp.raise_for_status()
            result = ''
            for line in resp.iter_lines():
                if not line:
                    continue
                try:
                    line = line.decode('utf-8')
                    if line.startswith('data: '):
                        json_data = json.loads(line[6:])
                        if json_data.get('choices'):
                            completion = json_data['choices'][0].get('delta', {}).get('content', '')
                            if completion:
                                result += completion
                except (json.JSONDecodeError, KeyError):
                    continue
            return result
        except requests.exceptions.RequestException as e:
            print(f'API request failed: {e}')
            return None





