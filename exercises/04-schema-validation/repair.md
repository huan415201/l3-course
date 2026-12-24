$original_prompt

<previous_output>
$previous_output
</previous_output>

<validation_errors>
$errors
</validation_errors>

<repair_instructions>
Your previous output failed validation, so the program could not use it. Fix every problem listed in <validation_errors>.
Values must match this schema exactly, including upper and lower case:
$schema

Return the complete corrected JSON object and no other text. Take values from the email; when the email does not contain a value, follow the rules in <output_format>.
</repair_instructions>
