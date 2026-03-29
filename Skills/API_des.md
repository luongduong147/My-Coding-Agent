<skill_metadata>
    <name>Professional API Development & Design</name>
    <description>Enforces RESTful standards, RFC 7807 error handling, validation, and rate limiting.</description>
    <version>1.1.0</version>
    <compatibility>Gemini 3 Flash, Claude Code v2.x</compatibility>
    <updated>2026-03-29</updated>
    <allowed_tools>Read, Write, Edit, Bash</allowed_tools>
</skill_metadata>

<http_status_standards>
    <category range="200-299" purpose="Success">
        <code value="200">OK - Resource retrieved/updated successfully.</code>
        <code value="201">Created - New resource created (POST).</code>
        <code value="204">No Content - Success but nothing to return (DELETE).</code>
    </category>
    <category range="400-499" purpose="Client Errors">
        <code value="400">Bad Request - Validation failed.</code>
        <code value="401">Unauthorized - Authentication missing.</code>
        <code value="403">Forbidden - Authenticated but no permission.</code>
        <code value="404">Not Found - Resource does not exist.</code>
        <code value="409">Conflict - Duplicate entry (e.g., Email exists).</code>
        <code value="429">Too Many Requests - Rate limit exceeded.</code>
    </category>
    <category range="500-599" purpose="Server Errors">
        <code value="500">Internal Error - Unexpected server-side bug.</code>
    </category>
</http_status_standards>

<error_handling_protocol>
    <standard name="RFC 7807 Problem Details">
        <structure>
            <![CDATA[
            {
              "type": "string (URL to error docs)",
              "title": "string (Short error title)",
              "status": "number (HTTP code)",
              "detail": "string (Specific human-readable info)",
              "instance": "string (Request ID/Correlation ID)",
              "errors": "object (Optional field-level validation errors)"
            }
            ]]>
        </structure>
    </standard>

    <security_rules>
        <rule id="SEC-1">NEVER expose stack traces or internal DB schemas in error responses.</rule>
        <rule id="SEC-2">Log detailed errors internally with Correlation ID, but return generic 'Internal Server Error' to users.</rule>
    </security_rules>
</error_handling_protocol>

<validation_protocol>
    <step id="1" name="Schema Validation">
        <action>Use Zod/Pydantic to enforce strict types and constraints.</action>
    </step>
    <step id="2" name="Sanitization">
        <action>Sanitize all string inputs using DOMPurify or equivalent to prevent XSS.</action>
    </step>
    <step id="3" name="Business Logic Check">
        <action>Verify uniqueness and referential integrity (e.g., check if Email exists before Create).</action>
    </step>
</validation_protocol>

<response_design>
    <success_format>
        <![CDATA[
        {
          "status": "success",
          "data": [],
          "meta": {
            "timestamp": "ISO-8601",
            "pagination": { "page": 1, "limit": 20, "total": 100 }
          }
        }
        ]]>
    </success_format>
    <correlation_id_header>x-correlation-id</correlation_id_header>
</response_design>

<rate_limiting_policy>
    <policy type="Global">100 requests / 15 minutes per IP.</policy>
    <policy type="Auth">5 failed attempts / 15 minutes (Strict).</policy>
</rate_limiting_policy>

<guardrails>
    <rule id="API-1" priority="MUST">Centralized error handler must wrap all route logic.</rule>
    <rule id="API-2" priority="MUST">All destructive actions (DELETE/PATCH) must be idempotent where possible.</rule>
    <rule id="API-3" priority="CRITICAL">Input validation must occur on the SERVER, regardless of client-side checks.</rule>
</guardrails>

<anti_patterns>
    <item>Returning 200 OK for failed operations.</item>
    <item>Directly passing req.body into database query methods (Mass Assignment).</item>
    <item>Using generic 500 errors for client-side mistakes (e.g., wrong ID).</item>
</anti_patterns>

<verification_checklist>
    <check>Specific HTTP status codes used?</check>
    <check>RFC 7807 compliance for errors?</check>
    <check>No sensitive data in logs/responses?</check>
    <check>Correlation IDs active for tracing?</check>
    <check>Rate limiting active on sensitive endpoints?</check>
</verification_checklist>