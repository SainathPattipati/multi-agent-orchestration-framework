# Contributing to Multi-Agent Orchestration Framework

We welcome contributions! This document provides guidelines and instructions.

## Code of Conduct

- Be respectful and inclusive
- Provide constructive feedback
- Focus on ideas, not individuals
- Help others learn and grow

## How to Contribute

### Reporting Bugs

1. Check if the issue already exists
2. Provide clear description with steps to reproduce
3. Include Python version, OS, and dependency versions
4. Add minimal reproducible example

### Proposing Features

1. Open an issue with detailed description
2. Explain use case and motivation
3. Discuss implementation approach with maintainers
4. Wait for approval before implementing

### Submitting Changes

1. Fork the repository
2. Create feature branch: `git checkout -b feature/my-feature`
3. Make changes with clear commits
4. Add tests for new functionality
5. Update documentation
6. Submit pull request

## Development Setup

```bash
# Clone repository
git clone https://github.com/SainathPattipati/multi-agent-orchestration-framework.git
cd multi-agent-orchestration-framework

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install development dependencies
pip install -e ".[dev]"

# Run tests
pytest tests/

# Run linting
ruff check src/
black src/
mypy src/
```

## Code Standards

### Style
- Follow PEP 8
- Use Black for formatting
- Use Ruff for linting
- Use MyPy for type checking

### Documentation
- Add docstrings to all functions/classes
- Use type hints
- Update README for user-facing changes
- Add architecture docs for structural changes

### Tests
- Write tests for new functionality
- Maintain >80% code coverage
- Use pytest for testing
- Mark async tests with @pytest.mark.asyncio

## Pull Request Process

1. Update documentation
2. Add tests for changes
3. Ensure all tests pass: `pytest tests/`
4. Run formatters: `black src/` and `ruff check src/`
5. Submit PR with clear description

## License

By contributing, you agree your code is licensed under MIT License.

## Questions?

Open an issue or contact the maintainers.
