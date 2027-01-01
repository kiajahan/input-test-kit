<?php
/**
 * For your own checks in PHP: require this file, then
 *
 *     run( array( 'name' => array( kind, function ) ) );
 *
 * kind: number, integer, decimal, date, phone, postcode or text.
 */
function run( array $checks ) {
	global $argv;

	$cases   = json_decode( file_get_contents( $argv[1] ), true );
	$results = array();

	foreach ( $checks as $name => list( $kind, $function ) ) {
		if ( ! in_array( $kind, array( 'number', 'integer', 'decimal', 'date', 'phone', 'postcode', 'text' ), true ) ) {
			fwrite( STDERR, "$name: unknown kind \"$kind\". Use one of: number, integer, decimal, date, phone, postcode, text.\n" );
			exit( 1 );
		}

		$types = 'number' === $kind ? array( 'integer', 'decimal' ) : array( $kind );

		foreach ( $cases as $case ) {
			if ( ! in_array( $case['type'], $types, true ) ) {
				continue;
			}

			$extra     = isset( $case['country'] ) ? array( $case['country'] ) : array();
			$error     = null;
			$crash     = null;
			$ignored   = null;
			$got       = kit_answer( $function, $case['input'], $extra, $ignored, $crash );
			$control   = kit_answer( $function, $case['control'], $extra, $error );
			$results[] = array(
				'name'    => (string) $name,
				'id'      => $case['id'],
				'got'     => $got,
				'crash'   => $crash,
				'control' => $control,
				'error'   => $error,
				'garbage' => kit_answer( $function, 'abc', $extra ),
			);
		}
	}

	file_put_contents( $argv[2], json_encode( $results, JSON_UNESCAPED_UNICODE | JSON_INVALID_UTF8_SUBSTITUTE ) );
}

/**
 * The returned value as text, or null when the function refused the input. $message is the error message, if any.
 * $crash is the same message if it usually means a mistake in the function, not a decision to refuse the input.
 */
function kit_answer( $function, $text, array $extra, &$message = null, &$crash = null ) {
	try {
		$value = $function( $text, ...$extra );
	} catch ( Throwable $error ) {
		$message = get_class( $error ) . ': ' . $error->getMessage();

		// A TypeError or ValueError can be a normal refusal, for example from an int parameter.
		if ( $error instanceof Error && ! $error instanceof TypeError && ! $error instanceof ValueError ) {
			$crash = $message;
		}

		return null;
	}

	if ( null === $value || false === $value || ( is_float( $value ) && is_nan( $value ) ) ) {
		return null;
	}

	return $value instanceof DateTimeInterface ? $value->format( 'Y-m-d' ) : (string) $value;
}
