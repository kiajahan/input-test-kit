<?php
require __DIR__ . '/../kit.php';

run(
	array(
		'(float)'         => array( 'number', function ( $text ) { return (float) $text; } ),
		'filter_var()'    => array( 'number', function ( $text ) { return filter_var( $text, FILTER_VALIDATE_FLOAT ); } ),
		'strtotime()'     => array( 'date', function ( $text ) { $time = strtotime( $text ); return $time ? date( 'Y-m-d', $time ) : null; } ),
		'trim()'          => array( 'text', 'trim' ),
	)
);
