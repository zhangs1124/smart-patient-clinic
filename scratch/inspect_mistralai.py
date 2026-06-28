import mistralai, sys
print('mistralai version:', getattr(mistralai, '__version__', 'unknown'))
print('has Mistral?', hasattr(mistralai, 'Mistral'))
print('has MistralClient?', hasattr(mistralai, 'MistralClient'))
print('dir Mistral?', [name for name in dir(mistralai) if 'Mistral' in name])
