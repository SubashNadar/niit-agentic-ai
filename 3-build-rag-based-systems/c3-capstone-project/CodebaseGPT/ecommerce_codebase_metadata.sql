-- E-Commerce Platform Codebase Metadata
-- SQL Schema and Sample Data for CodebaseGPT Analysis

-- ============================================================================
-- TABLE 1: code_files
-- Stores metadata about source code files in the e-commerce platform
-- ============================================================================

CREATE TABLE IF NOT EXISTS code_files (
    file_id SERIAL PRIMARY KEY,
    file_path VARCHAR(500) NOT NULL,
    file_name VARCHAR(255) NOT NULL,
    file_type VARCHAR(50), -- 'source', 'test', 'config', 'documentation'
    language VARCHAR(50),
    module_name VARCHAR(255),
    lines_of_code INTEGER,
    complexity_score FLOAT,
    created_date DATE,
    last_modified DATE,
    author VARCHAR(100),
    description TEXT,
    UNIQUE(file_path)
);

-- Sample data for code_files
INSERT INTO code_files (file_path, file_name, file_type, language, module_name, lines_of_code, complexity_score, created_date, last_modified, author, description) VALUES
('src/auth/login.py', 'login.py', 'source', 'Python', 'authentication', 245, 8.5, '2024-11-10', '2025-01-15', 'john.doe', 'User authentication with JWT token generation and password hashing using bcrypt'),
('src/auth/middleware.py', 'middleware.py', 'source', 'Python', 'authentication', 167, 6.2, '2024-11-12', '2025-01-14', 'jane.smith', 'Authentication middleware for request validation and token verification'),
('src/auth/oauth.py', 'oauth.py', 'source', 'Python', 'authentication', 198, 7.8, '2024-11-15', '2025-01-10', 'john.doe', 'OAuth2 authentication flow implementation for social login'),
('src/api/routes.py', 'routes.py', 'source', 'Python', 'api', 412, 12.3, '2024-11-08', '2025-01-20', 'jane.smith', 'FastAPI endpoint definitions for user, product, and order management'),
('src/api/validators.py', 'validators.py', 'source', 'Python', 'api', 198, 5.4, '2024-11-20', '2025-01-19', 'alice.johnson', 'Pydantic schemas for request/response validation'),
('src/api/dependencies.py', 'dependencies.py', 'source', 'Python', 'api', 134, 4.8, '2024-11-18', '2025-01-12', 'john.doe', 'FastAPI dependency injection functions for authentication and database sessions'),
('src/db/models.py', 'models.py', 'source', 'Python', 'database', 523, 9.7, '2024-11-05', '2025-01-18', 'bob.wilson', 'SQLAlchemy ORM models for User, Product, Order, and Payment entities'),
('src/db/connection.py', 'connection.py', 'source', 'Python', 'database', 89, 3.2, '2024-11-05', '2025-01-12', 'bob.wilson', 'Database connection pool management with async support'),
('src/db/migrations/001_initial.py', '001_initial.py', 'source', 'Python', 'database', 156, 4.5, '2024-11-05', '2024-11-05', 'bob.wilson', 'Initial database schema migration'),
('src/services/user_service.py', 'user_service.py', 'source', 'Python', 'services', 312, 10.2, '2024-11-22', '2025-01-17', 'alice.johnson', 'Business logic for user registration, profile updates, and account management'),
('src/services/product_service.py', 'product_service.py', 'source', 'Python', 'services', 278, 8.9, '2024-11-25', '2025-01-15', 'jane.smith', 'Product inventory management and search functionality'),
('src/services/order_service.py', 'order_service.py', 'source', 'Python', 'services', 345, 11.4, '2024-12-01', '2025-01-18', 'john.doe', 'Order processing workflow including validation and status tracking'),
('src/services/payment_service.py', 'payment_service.py', 'source', 'Python', 'services', 234, 9.1, '2024-12-05', '2025-01-16', 'bob.wilson', 'Stripe payment integration for processing transactions and refunds'),
('src/services/notification_service.py', 'notification_service.py', 'source', 'Python', 'services', 189, 6.7, '2024-12-10', '2025-01-14', 'alice.johnson', 'Email and SMS notification service for order updates'),
('src/utils/validators.py', 'validators.py', 'source', 'Python', 'utilities', 178, 5.1, '2024-11-15', '2025-01-13', 'jane.smith', 'Common validation functions for email, phone, and credit card formats'),
('src/utils/helpers.py', 'helpers.py', 'source', 'Python', 'utilities', 145, 4.3, '2024-11-16', '2025-01-11', 'john.doe', 'General utility functions for date formatting and string manipulation'),
('src/utils/encryption.py', 'encryption.py', 'source', 'Python', 'utilities', 98, 6.5, '2024-11-20', '2025-01-08', 'bob.wilson', 'Encryption utilities for sensitive data using AES-256'),
('src/config/settings.py', 'settings.py', 'config', 'Python', 'configuration', 134, 3.8, '2024-11-05', '2025-01-10', 'john.doe', 'Application configuration and environment variable management'),
('src/config/database.yaml', 'database.yaml', 'config', 'YAML', 'configuration', 45, 1.2, '2024-11-05', '2025-01-08', 'bob.wilson', 'Database connection string configuration'),
('tests/test_auth.py', 'test_auth.py', 'test', 'Python', 'tests', 378, 7.9, '2024-11-12', '2025-01-16', 'jane.smith', 'Unit tests for authentication module with pytest'),
('tests/test_api.py', 'test_api.py', 'test', 'Python', 'tests', 489, 9.8, '2024-11-22', '2025-01-21', 'alice.johnson', 'Integration tests for API endpoints using TestClient'),
('tests/test_services.py', 'test_services.py', 'test', 'Python', 'tests', 298, 8.2, '2024-12-01', '2025-01-15', 'john.doe', 'Unit tests for service layer business logic'),
('tests/test_payments.py', 'test_payments.py', 'test', 'Python', 'tests', 267, 8.7, '2024-12-05', '2025-01-14', 'bob.wilson', 'Payment processing tests with mocked Stripe API'),
('README.md', 'README.md', 'documentation', 'Markdown', 'documentation', 156, 1.0, '2024-11-05', '2025-01-22', 'john.doe', 'Project setup instructions and API documentation'),
('requirements.txt', 'requirements.txt', 'config', 'Text', 'configuration', 42, 0.5, '2024-11-05', '2025-01-09', 'jane.smith', 'Python package dependencies including FastAPI, SQLAlchemy, and Stripe'),
('.env.example', '.env.example', 'config', 'Text', 'configuration', 28, 0.3, '2024-11-05', '2025-01-05', 'john.doe', 'Environment variable template file');


-- ============================================================================
-- TABLE 2: function_definitions
-- Stores information about functions/methods in the codebase
-- ============================================================================

CREATE TABLE IF NOT EXISTS function_definitions (
    function_id SERIAL PRIMARY KEY,
    file_id INTEGER REFERENCES code_files(file_id),
    function_name VARCHAR(255) NOT NULL,
    class_name VARCHAR(255), -- NULL if not a class method
    line_start INTEGER,
    line_end INTEGER,
    parameters TEXT,
    return_type VARCHAR(100),
    is_async BOOLEAN DEFAULT FALSE,
    is_public BOOLEAN DEFAULT TRUE,
    docstring TEXT,
    complexity_score FLOAT
);

-- Sample data for function_definitions
INSERT INTO function_definitions (file_id, function_name, class_name, line_start, line_end, parameters, return_type, is_async, is_public, docstring, complexity_score) VALUES
(1, 'verify_password', NULL, 15, 17, 'plain_password: str, hashed_password: str', 'bool', FALSE, TRUE, 'Verify a plain password against its bcrypt hash', 2.1),
(1, 'get_password_hash', NULL, 19, 21, 'password: str', 'str', FALSE, TRUE, 'Generate bcrypt hash for a password', 1.5),
(1, 'create_access_token', NULL, 23, 28, 'data: dict, expires_delta: timedelta', 'str', FALSE, TRUE, 'Create a JWT access token with expiration', 3.4),
(1, 'authenticate_user', NULL, 30, 38, 'email: str, password: str', 'User', TRUE, TRUE, 'Authenticate user credentials and return user object', 4.7),
(7, '__init__', 'User', 12, 22, 'self, email: str, password: str, full_name: str', 'None', FALSE, TRUE, 'Initialize User model instance', 2.3),
(7, 'verify_password', 'User', 24, 26, 'self, password: str', 'bool', FALSE, TRUE, 'Verify password against stored hash', 2.1),
(7, 'get_by_email', 'User', 28, 32, 'cls, email: str', 'User', TRUE, TRUE, 'Query user by email address', 2.8),
(7, '__init__', 'Product', 45, 54, 'self, name: str, price: float, stock: int', 'None', FALSE, TRUE, 'Initialize Product model instance', 2.0),
(7, 'is_in_stock', 'Product', 56, 58, 'self', 'bool', FALSE, TRUE, 'Check if product has available stock', 1.5),
(10, 'create_user', 'UserService', 18, 35, 'self, email: str, password: str, full_name: str', 'User', TRUE, TRUE, 'Create new user account with validation', 6.8),
(10, 'update_profile', 'UserService', 37, 48, 'self, user_id: int, data: dict', 'User', TRUE, TRUE, 'Update user profile information', 5.2),
(10, 'deactivate_account', 'UserService', 50, 58, 'self, user_id: int', 'bool', TRUE, TRUE, 'Soft delete user account', 3.9),
(13, 'process_payment', 'PaymentService', 15, 42, 'self, order_id: int, amount: Decimal', 'Payment', TRUE, TRUE, 'Process payment via Stripe API', 8.5),
(13, 'refund_payment', 'PaymentService', 44, 58, 'self, payment_id: int', 'bool', TRUE, TRUE, 'Issue refund for completed payment', 6.3),
(13, 'validate_card', 'PaymentService', 60, 68, 'self, card_number: str', 'bool', FALSE, FALSE, 'Validate credit card format and checksum', 4.2);


-- ============================================================================
-- TABLE 3: code_dependencies
-- Stores import relationships between files
-- ============================================================================

CREATE TABLE IF NOT EXISTS code_dependencies (
    dependency_id SERIAL PRIMARY KEY,
    source_file_id INTEGER REFERENCES code_files(file_id),
    target_file_path VARCHAR(500),
    import_type VARCHAR(50), -- 'module', 'class', 'function', 'external_package'
    imported_items TEXT, -- Comma-separated list of imported items
    is_external BOOLEAN DEFAULT FALSE
);

-- Sample data for code_dependencies
INSERT INTO code_dependencies (source_file_id, target_file_path, import_type, imported_items, is_external) VALUES
(1, 'jose', 'external_package', 'JWTError, jwt', TRUE),
(1, 'passlib.context', 'external_package', 'CryptContext', TRUE),
(1, 'fastapi', 'external_package', 'HTTPException, status', TRUE),
(1, 'src/db/models.py', 'class', 'User', FALSE),
(1, 'src/config/settings.py', 'module', 'settings', FALSE),
(2, 'src/db/models.py', 'class', 'User, Session', FALSE),
(2, 'src/auth/login.py', 'function', 'verify_password', FALSE),
(4, 'fastapi', 'external_package', 'APIRouter, HTTPException, Depends', TRUE),
(4, 'src/auth/login.py', 'function', 'authenticate_user, create_access_token', FALSE),
(4, 'src/services/user_service.py', 'class', 'UserService', FALSE),
(4, 'src/services/product_service.py', 'class', 'ProductService', FALSE),
(4, 'src/services/order_service.py', 'class', 'OrderService', FALSE),
(5, 'pydantic', 'external_package', 'BaseModel, Field, validator', TRUE),
(7, 'sqlalchemy', 'external_package', 'Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text', TRUE),
(7, 'sqlalchemy.orm', 'external_package', 'relationship', TRUE),
(8, 'sqlalchemy', 'external_package', 'create_engine', TRUE),
(8, 'sqlalchemy.ext.asyncio', 'external_package', 'AsyncSession, create_async_engine', TRUE),
(10, 'src/db/models.py', 'class', 'User', FALSE),
(10, 'src/db/connection.py', 'function', 'get_session', FALSE),
(10, 'src/utils/validators.py', 'function', 'validate_email', FALSE),
(11, 'src/db/models.py', 'class', 'Product', FALSE),
(12, 'src/db/models.py', 'class', 'Order, OrderItem', FALSE),
(12, 'src/services/product_service.py', 'class', 'ProductService', FALSE),
(13, 'stripe', 'external_package', 'Charge, Refund', TRUE),
(13, 'src/db/models.py', 'class', 'Payment, Order', FALSE),
(13, 'src/config/settings.py', 'module', 'settings', FALSE),
(20, 'pytest', 'external_package', 'pytest, fixture', TRUE),
(20, 'src/auth/login.py', 'function', 'authenticate_user, create_access_token', FALSE),
(21, 'fastapi.testclient', 'external_package', 'TestClient', TRUE),
(21, 'src/api/routes.py', 'module', 'router', FALSE);


-- ============================================================================
-- TABLE 4: api_endpoints
-- Stores REST API endpoint documentation
-- ============================================================================

CREATE TABLE IF NOT EXISTS api_endpoints (
    endpoint_id SERIAL PRIMARY KEY,
    file_id INTEGER REFERENCES code_files(file_id),
    http_method VARCHAR(10),
    endpoint_path VARCHAR(500),
    function_name VARCHAR(255),
    requires_auth BOOLEAN DEFAULT TRUE,
    request_body_schema VARCHAR(255),
    response_schema VARCHAR(255),
    description TEXT,
    status_codes TEXT -- JSON array of possible status codes
);

-- Sample data for api_endpoints
INSERT INTO api_endpoints (file_id, http_method, endpoint_path, function_name, requires_auth, request_body_schema, response_schema, description, status_codes) VALUES
(4, 'POST', '/api/v1/auth/login', 'login', FALSE, 'LoginRequest', 'TokenResponse', 'User login with email and password credentials', '[200, 401, 422]'),
(4, 'POST', '/api/v1/auth/register', 'register', FALSE, 'RegisterRequest', 'UserResponse', 'Create new user account', '[201, 400, 422]'),
(4, 'GET', '/api/v1/users/profile', 'get_profile', TRUE, NULL, 'UserResponse', 'Get authenticated user profile information', '[200, 401]'),
(4, 'PUT', '/api/v1/users/profile', 'update_profile', TRUE, 'UpdateProfileRequest', 'UserResponse', 'Update user profile data', '[200, 401, 422]'),
(4, 'GET', '/api/v1/products', 'list_products', FALSE, NULL, 'ProductListResponse', 'List all products with pagination and filters', '[200, 422]'),
(4, 'GET', '/api/v1/products/{id}', 'get_product', FALSE, NULL, 'ProductResponse', 'Get single product by ID', '[200, 404]'),
(4, 'POST', '/api/v1/products', 'create_product', TRUE, 'CreateProductRequest', 'ProductResponse', 'Create new product (admin only)', '[201, 401, 403, 422]'),
(4, 'POST', '/api/v1/orders', 'create_order', TRUE, 'CreateOrderRequest', 'OrderResponse', 'Create new order from shopping cart', '[201, 401, 400, 422]'),
(4, 'GET', '/api/v1/orders/{id}', 'get_order', TRUE, NULL, 'OrderResponse', 'Get order details by ID', '[200, 401, 404]'),
(4, 'POST', '/api/v1/payments/process', 'process_payment', TRUE, 'PaymentRequest', 'PaymentResponse', 'Process payment for an order', '[200, 401, 400, 422]');


-- ============================================================================
-- TABLE 5: test_coverage
-- Stores test coverage information for code files
-- ============================================================================

CREATE TABLE IF NOT EXISTS test_coverage (
    coverage_id SERIAL PRIMARY KEY,
    source_file_id INTEGER REFERENCES code_files(file_id),
    test_file_id INTEGER REFERENCES code_files(file_id),
    coverage_percentage FLOAT,
    lines_covered INTEGER,
    lines_total INTEGER,
    branches_covered INTEGER,
    branches_total INTEGER,
    last_run_date TIMESTAMP
);

-- Sample data for test_coverage
INSERT INTO test_coverage (source_file_id, test_file_id, coverage_percentage, lines_covered, lines_total, branches_covered, branches_total, last_run_date) VALUES
(1, 20, 92.5, 227, 245, 18, 20, '2025-01-16 10:30:00'),
(2, 20, 88.0, 147, 167, 14, 16, '2025-01-16 10:30:00'),
(4, 21, 85.2, 351, 412, 28, 34, '2025-01-21 14:15:00'),
(7, 22, 78.5, 411, 523, 22, 30, '2025-01-15 09:45:00'),
(10, 22, 94.0, 293, 312, 24, 26, '2025-01-15 09:45:00'),
(11, 22, 82.0, 228, 278, 18, 22, '2025-01-15 09:45:00'),
(13, 23, 76.5, 179, 234, 16, 22, '2025-01-14 11:20:00');


-- ============================================================================
-- USEFUL QUERIES FOR CODEBASE ANALYSIS
-- ============================================================================

-- Query 1: Find all files in a specific module
-- SELECT file_path, file_name, lines_of_code, complexity_score
-- FROM code_files
-- WHERE module_name = 'authentication'
-- ORDER BY complexity_score DESC;

-- Query 2: Get all functions in a file with their complexity
-- SELECT f.function_name, f.class_name, f.parameters, f.return_type, f.complexity_score
-- FROM function_definitions f
-- JOIN code_files c ON f.file_id = c.file_id
-- WHERE c.file_path = 'src/auth/login.py'
-- ORDER BY f.line_start;

-- Query 3: Find all dependencies for a file
-- SELECT c.file_path as source_file, cd.target_file_path, cd.imported_items, cd.is_external
-- FROM code_dependencies cd
-- JOIN code_files c ON cd.source_file_id = c.file_id
-- WHERE c.file_path = 'src/services/payment_service.py';

-- Query 4: List all API endpoints with their authentication requirements
-- SELECT http_method, endpoint_path, function_name, requires_auth, description
-- FROM api_endpoints
-- ORDER BY endpoint_path;

-- Query 5: Find files with low test coverage (below 80%)
-- SELECT c.file_path, c.module_name, tc.coverage_percentage, tc.lines_covered, tc.lines_total
-- FROM test_coverage tc
-- JOIN code_files c ON tc.source_file_id = c.file_id
-- WHERE tc.coverage_percentage < 80
-- ORDER BY tc.coverage_percentage ASC;

-- Query 6: Get most complex functions across the codebase
-- SELECT c.file_path, f.function_name, f.class_name, f.complexity_score
-- FROM function_definitions f
-- JOIN code_files c ON f.file_id = c.file_id
-- WHERE f.complexity_score > 8.0
-- ORDER BY f.complexity_score DESC;

-- Query 7: Find all external dependencies (packages)
-- SELECT DISTINCT target_file_path as package_name, 
--        COUNT(*) as usage_count,
--        STRING_AGG(DISTINCT imported_items, ', ') as items_imported
-- FROM code_dependencies
-- WHERE is_external = TRUE
-- GROUP BY target_file_path
-- ORDER BY usage_count DESC;

-- Query 8: Get statistics by module
-- SELECT module_name,
--        COUNT(*) as file_count,
--        SUM(lines_of_code) as total_lines,
--        AVG(complexity_score) as avg_complexity
-- FROM code_files
-- WHERE file_type = 'source'
-- GROUP BY module_name
-- ORDER BY total_lines DESC;
