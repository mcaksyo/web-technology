$ErrorActionPreference = 'Stop'
$PSDefaultParameterValues['Invoke-RestMethod:TimeoutSec'] = 10

function Send-DemoPost($Service, $Path, $Body) {
    $params = @{
        Method = 'Post'
        Uri = "http://127.0.0.1:${Service}/$Path"
        StatusCodeVariable = 'status'
    }
    if ($null -ne $Body) {
        $params.ContentType = 'application/json; charset=utf-8'
        $params.Body = ConvertTo-Json -InputObject $Body -Compress
    }
    $record = Invoke-RestMethod @params
    if ($status -ne 201) { throw "POST /$Path expected HTTP 201, got $status" }
    Write-Host "HTTP $status POST /$Path"
    return $record
}

$suffix = [guid]::NewGuid().ToString('N').Substring(0, 8)
$user = Send-DemoPost 8101 'users/' @{
    name = 'Участник ПЗ №12'
    email = "practice12-$suffix@example.com"
    password = [guid]::NewGuid().ToString('N')
}
$game = Send-DemoPost 8102 'games/' @{
    name = 'Каркассон'
    description = 'Настольная игра с выкладыванием тайлов.'
    genre = 'Стратегии'
    min_players = 2
    max_players = 5
    min_age = 7
    rental_price = '350.00'
    copy_count = 1
}
$gamePath = "http://127.0.0.1:8102/games/$($game.id)"
$copy = Invoke-RestMethod "$gamePath/copies" | Select-Object -First 1
$today = (Get-Date).Date
$bookingDetails = @{
    user_id = $user.id
    game_copy_id = $copy.id
    start_date = $today.ToString('yyyy-MM-dd')
    end_date = $today.AddDays(2).ToString('yyyy-MM-dd')
}
$booking = Send-DemoPost 8103 'bookings/' $bookingDetails
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8103/bookings/' `
    -ContentType 'application/json' -Body (ConvertTo-Json $bookingDetails) `
    -SkipHttpErrorCheck -StatusCodeVariable duplicateStatus | Out-Null
if ($duplicateStatus -ne 409) { throw "Expected HTTP 409 for overlapping booking, got $duplicateStatus" }
Write-Host "HTTP $duplicateStatus POST /bookings/ (overlapping dates)"
$payment = Send-DemoPost 8105 "payments/from-booking/$($booking.id)" @{ payment_method = 'карта' }
$rental = Send-DemoPost 8104 "rentals/from-booking/$($booking.id)" $null
$overview = Invoke-RestMethod 'http://127.0.0.1:8102/overview/rentals'
if ($booking.status -ne 'confirmed' -or [decimal]$booking.total_price -ne 700 -or
    $payment.status -ne 'paid' -or [decimal]$payment.amount -ne 700 -or
    $rental.status -ne 'issued' -or $rental.id -notin $overview.id) {
    throw 'Unexpected result in the end-to-end rental scenario'
}
Write-Host "Booking #$($booking.id): $($booking.status), payment #$($payment.id): $($payment.status), rental #$($rental.id): $($rental.status)"
Write-Host "Total: 700 RUB. Catalog overview returned the rental."
Write-Host "Swagger GET game #$($game.id): http://127.0.0.1:8102/docs"
