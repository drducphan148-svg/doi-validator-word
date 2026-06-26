from setuptools import setup, find_packages

setup(
    name='doi-validator-word',
    version='1.0.0',
    description='Tự động kiểm tra, đánh số và tạo danh mục tài liệu tham khảo trong Word',
    long_description=open('README.md', encoding='utf-8').read(),
    long_description_content_type='text/markdown',
    author='Your Name',
    author_email='user@example.com',
    url='https://github.com/your-username/doi-validator-word',
    packages=find_packages(),
    include_package_data=True,
    install_requires=[
        'requests>=2.28.0',
        'python-docx>=0.8.11',
    ],
    entry_points={
        'console_scripts': [
            'doi-validator=src.cli:main',
        ],
    },
    classifiers=[
        'Development Status :: 4 - Beta',
        'Intended Audience :: Science/Research',
        'License :: OSI Approved :: MIT License',
        'Programming Language :: Python :: 3',
        'Topic :: Text Processing :: Word Processing',
        'Topic :: Scientific/Engineering :: Medical Science Apps.',
    ],
    python_requires='>=3.8',
)
