<#
.SYNOPSIS
Запускает автотесты ЛР2.

.PARAMETER List
Показывает краткое описание каждого теста без запуска.
#>
[CmdletBinding()]
param(
    [switch]$List
)

$ErrorActionPreference = 'Stop'

$testDescriptions = [ordered]@{
    test_users_password_hash_and_unique_email = 'Проверяет регистрацию, уникальность email и хранение пароля как хеша scrypt с отдельной солью.'
    test_catalog_validation_and_persistence_after_restart = 'Проверяет валидацию, редактирование, архивирование, восстановление и сохранение игры с экземпляром после перезапуска.'
    test_copy_count_protects_booked_instances = 'Проверяет создание инвентарных номеров, изменение количества экземпляров и защиту забронированных экземпляров от списания.'
    test_booking_conflicts_boundaries_and_cancel = 'Проверяет стоимость и даты бронирования, доступность соседних дат, отклонение пересечений и повторную бронь после отмены.'
    test_simultaneous_bookings_create_one_record = 'Отправляет два одновременных запроса на один экземпляр. В SQLite должна появиться одна бронь.'
    test_rental_extension_return_and_ui = 'Проверяет выдачу, продление, возврат игры и отражение этих изменений в API веб-интерфейса.'
    test_payment_and_refund_limits = 'Проверяет учебную оплату, частичный и полный возврат, отклонение превышения остатка и условия отмены брони.'
    test_unavailable_dependency_returns_503 = 'Проверяет HTTP 503 при недоступном каталоге. Бронь в таком случае не создаётся.'
    test_swagger_and_catalog_ui = 'Проверяет Swagger и OpenAPI пяти сервисов, страницу каталога и загрузку её файлов.'
    test_browser_api_persists_review_and_admin_access = 'Проверяет изменение роли через API интерфейса и запись одного отзыва от арендатора после возврата игры.'
    test_full_rental_lifecycle_across_services = 'Связывает все пять сервисов и проверяет регистрацию, экземпляр, бронирование, оплату, выдачу, возврат игры и полный возврат средств.'
}

if ($List) {
    foreach ($test in $testDescriptions.GetEnumerator()) {
        Write-Output "$($test.Key) — $($test.Value)"
    }
    return
}

Push-Location -LiteralPath $PSScriptRoot
try {
    $testPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $testPython -PathType Leaf)) {
        python -m venv .venv
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }

    & $testPython -m pip install --quiet --disable-pip-version-check -r requirements-test.txt
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    & $testPython -m pytest -v
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
